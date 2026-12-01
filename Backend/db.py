import os
import json
import logging
import sqlite3
import tempfile
import hashlib
import hmac
import secrets
from urllib.parse import urlparse, quote_plus
from config import (
    PG_HOST, PG_PORT, PG_USER, PG_PASSWORD, PG_DATABASE, DATABASE_URL as CFG_DATABASE_URL
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def generate_password_hash(password: str, method: str = 'pbkdf2:sha256', iterations: int = 260000) -> str:
    """
    Standard PBKDF2-SHA256 password hasher implemented using Python standard library.
    """
    salt = secrets.token_hex(8)
    h = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), salt.encode('utf-8'), iterations).hex()
    return f"pbkdf2:sha256:{iterations}${salt}${h}"

def check_password_hash(stored_hash: str, password: str) -> bool:
    """
    Pure-Python password hash verifier supporting standard PBKDF2-SHA256 and legacy hashes.
    """
    if not stored_hash or not isinstance(stored_hash, str):
        return False
    if stored_hash.startswith('pbkdf2:sha256:'):
        try:
            parts = stored_hash.split('$')
            if len(parts) == 3:
                iterations = int(parts[0].split(':')[-1])
                salt = parts[1]
                expected_hash = parts[2]
                calc_hash = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), salt.encode('utf-8'), iterations).hex()
                return hmac.compare_digest(expected_hash, calc_hash)
        except Exception:
            pass
    try:
        from werkzeug.security import check_password_hash as _fallback_check
        return _fallback_check(stored_hash, password)
    except Exception:
        return False

def get_database_url():
    """
    Returns the active PostgreSQL DATABASE_URL.
    Reads from config or dynamically builds a standard connection URL.
    Normalizes 'postgres://' to 'postgresql://'.
    """
    raw_url = (CFG_DATABASE_URL or os.environ.get('DATABASE_URL', '')).strip()
    if raw_url:
        if raw_url.startswith('postgres://'):
            raw_url = raw_url.replace('postgres://', 'postgresql://', 1)
        return raw_url
    
    pwd = f":{quote_plus(PG_PASSWORD)}" if PG_PASSWORD else ""
    return f"postgresql://{PG_USER}{pwd}@{PG_HOST}:{PG_PORT}/{PG_DATABASE}"

def replace_database_url(new_db_name, url=None):
    target = url or get_database_url()
    try:
        parsed = urlparse(target)
        new_path = f"/{new_db_name}"
        if parsed.query:
            new_path += f"?{parsed.query}"
        return f"{parsed.scheme}://{parsed.netloc}{new_path}"
    except Exception:
        pwd = f":{quote_plus(PG_PASSWORD)}" if PG_PASSWORD else ""
        return f"postgresql://{PG_USER}{pwd}@{PG_HOST}:{PG_PORT}/{new_db_name}"

def get_admin_database_url(admin_db='postgres'):
    return replace_database_url(admin_db)

def get_database_name(url=None):
    target = url or get_database_url()
    try:
        parsed = urlparse(target)
        name = parsed.path.lstrip('/')
        if '?' in name:
            name = name.split('?')[0]
        return name or PG_DATABASE
    except Exception:
        return PG_DATABASE

DATABASE_URL = get_database_url()
SQLITE_FALLBACK_DB = os.path.join(os.path.dirname(__file__), 'database.db')
USE_POSTGRES = True

_WRITABLE_SQLITE_PATH = None

def get_writable_sqlite_path():
    global _WRITABLE_SQLITE_PATH
    if _WRITABLE_SQLITE_PATH:
        return _WRITABLE_SQLITE_PATH
    try:
        test_file = os.path.join(os.path.dirname(SQLITE_FALLBACK_DB), '._test_write.tmp')
        with open(test_file, 'w') as f:
            f.write('1')
        if os.path.exists(test_file):
            os.remove(test_file)
        _WRITABLE_SQLITE_PATH = SQLITE_FALLBACK_DB
    except Exception:
        _WRITABLE_SQLITE_PATH = os.path.join(tempfile.gettempdir(), 'learning_assistant_fallback.db')
    return _WRITABLE_SQLITE_PATH

try:
    import psycopg2
    from psycopg2.extras import RealDictCursor
    from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT
except ImportError:
    psycopg2 = None
    RealDictCursor = None
    logger.warning("psycopg2 is not installed. Database will use SQLite fallback.")

def get_pg_admin_connection():
    if not psycopg2:
        return None
    admin_url = get_admin_database_url('postgres')
    try:
        conn = psycopg2.connect(admin_url, connect_timeout=5)
        conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
        return conn
    except Exception as e:
        logger.warning(f"Could not connect to PostgreSQL admin DB via URL ({admin_url}): {e}")
        try:
            conn = psycopg2.connect(
                host=PG_HOST,
                port=PG_PORT,
                user=PG_USER,
                password=PG_PASSWORD,
                database='postgres',
                connect_timeout=3
            )
            conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
            return conn
        except Exception:
            return None

def ensure_postgres_database_exists():
    if not psycopg2:
        return False
    target_db = get_database_name()
    try:
        admin_conn = get_pg_admin_connection()
        if not admin_conn:
            return False
        with admin_conn.cursor() as cur:
            cur.execute("SELECT 1 FROM pg_catalog.pg_database WHERE datname = %s", (target_db,))
            exists = cur.fetchone()
            if not exists:
                logger.info(f"Database '{target_db}' not found. Creating it...")
                cur.execute(f'CREATE DATABASE "{target_db}"')
                logger.info(f"Database '{target_db}' created successfully.")
        admin_conn.close()
        return True
    except Exception as e:
        logger.warning(f"Failed to ensure PostgreSQL database '{target_db}': {e}")
        return False

def is_postgres_available():
    import socket
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(0.3)
        port = int(PG_PORT) if str(PG_PORT).isdigit() else 5432
        res = sock.connect_ex((PG_HOST or 'localhost', port))
        sock.close()
        return res == 0
    except Exception:
        return False

def get_db_connection():
    global USE_POSTGRES
    if USE_POSTGRES and psycopg2:
        if not is_postgres_available():
            USE_POSTGRES = False
        else:
            db_url = get_database_url()
            try:
                conn = psycopg2.connect(db_url, connect_timeout=1)
                return conn, 'postgres'
            except Exception as e:
                USE_POSTGRES = False
                logger.info(f"PostgreSQL connection failed ({e}). Using resilient SQLite: {SQLITE_FALLBACK_DB}")

    db_path = get_writable_sqlite_path()
    sqlite_conn = sqlite3.connect(db_path, timeout=10.0)
    sqlite_conn.row_factory = sqlite3.Row
    return sqlite_conn, 'sqlite'

def init_db():
    conn, db_type = get_db_connection()
    try:
        cur = conn.cursor()
        if db_type == 'postgres':
            cur.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id SERIAL PRIMARY KEY,
                first_name VARCHAR(100) NOT NULL,
                last_name VARCHAR(100) NOT NULL,
                username VARCHAR(100) UNIQUE NOT NULL,
                email VARCHAR(150) UNIQUE NOT NULL,
                password VARCHAR(255) NOT NULL,
                profile_image VARCHAR(255) DEFAULT 'profile_images/default.png',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS model_metrics (
                id SERIAL PRIMARY KEY,
                user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
                model_type VARCHAR(50) NOT NULL,
                dataset_name VARCHAR(255),
                dataset_size_kb NUMERIC(10, 2),
                vocab_size INTEGER,
                epochs INTEGER,
                final_loss NUMERIC(8, 4),
                final_accuracy NUMERIC(6, 2),
                val_loss NUMERIC(8, 4),
                val_accuracy NUMERIC(6, 2),
                history_json TEXT,
                model_filepath VARCHAR(255),
                trained_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS evaluation_history (
                id SERIAL PRIMARY KEY,
                user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
                ref_filename VARCHAR(255),
                student_filename VARCHAR(255),
                score NUMERIC(5, 2),
                similarity_pct NUMERIC(5, 2),
                keyword_coverage_pct NUMERIC(5, 2),
                completeness_score NUMERIC(5, 2),
                feedback TEXT,
                evaluated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            """)
            conn.commit()
            logger.info("PostgreSQL tables verified/created successfully.")
        else:
            cur.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                first_name TEXT,
                last_name TEXT,
                username TEXT UNIQUE NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL,
                profile_image TEXT DEFAULT 'profile_images/default.png',
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            );
            """)
            cur.execute("""
            CREATE TABLE IF NOT EXISTS model_metrics (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                model_type TEXT NOT NULL,
                dataset_name TEXT,
                dataset_size_kb REAL,
                vocab_size INTEGER,
                epochs INTEGER,
                final_loss REAL,
                final_accuracy REAL,
                val_loss REAL,
                val_accuracy REAL,
                history_json TEXT,
                model_filepath TEXT,
                trained_at DATETIME DEFAULT CURRENT_TIMESTAMP
            );
            """)
            cur.execute("""
            CREATE TABLE IF NOT EXISTS evaluation_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                ref_filename TEXT,
                student_filename TEXT,
                score REAL,
                similarity_pct REAL,
                keyword_coverage_pct REAL,
                completeness_score REAL,
                feedback TEXT,
                evaluated_at DATETIME DEFAULT CURRENT_TIMESTAMP
            );
            """)
            conn.commit()
            logger.info("SQLite fallback tables verified/created successfully.")
        cur.close()
    except Exception as e:
        logger.error(f"Error during init_db: {e}")
        if conn:
            conn.rollback()
    finally:
        if conn:
            conn.close()

def query_db(query, params=(), one=False, commit=False):
    conn, db_type = get_db_connection()
    try:
        if db_type == 'postgres':
            cur = conn.cursor(cursor_factory=RealDictCursor)
        else:
            cur = conn.cursor()
            query = query.replace('%s', '?')

        cur.execute(query, params)

        if commit:
            conn.commit()
            last_id = None
            if db_type == 'postgres':
                try:
                    last_id = cur.fetchone()
                except Exception:
                    pass
            else:
                last_id = cur.lastrowid
            cur.close()
            return last_id

        if one:
            result = cur.fetchone()
            if result and db_type == 'sqlite':
                result = dict(result)
        else:
            result = cur.fetchall()
            if result and db_type == 'sqlite':
                result = [dict(r) for r in result]

        cur.close()
        return result
    except Exception as e:
        logger.error(f"Database query error: {e} | Query: {query}")
        if conn:
            conn.rollback()
        raise e
    finally:
        if conn:
            conn.close()

def get_user_by_username(username):
    return query_db("SELECT * FROM users WHERE username = %s", (username,), one=True)

def get_user_by_email(email):
    return query_db("SELECT * FROM users WHERE email = %s", (email,), one=True)

def get_user_by_id(user_id):
    return query_db("SELECT * FROM users WHERE id = %s", (user_id,), one=True)

def create_user(first_name, last_name, username, email, password):
    if not (password.startswith('pbkdf2:') or password.startswith('scrypt:') or password.startswith('argon2:')):
        password_to_store = generate_password_hash(password, method='pbkdf2:sha256')
    else:
        password_to_store = password

    query = """
        INSERT INTO users (first_name, last_name, username, email, password, profile_image)
        VALUES (%s, %s, %s, %s, %s, 'profile_images/default.png')
    """
    return query_db(query, (first_name, last_name, username, email, password_to_store), commit=True)

def verify_user(username, password):
    user = get_user_by_username(username)
    if not user:
        return None

    stored_pwd = user.get('password', '')
    try:
        if check_password_hash(stored_pwd, password):
            return user
    except Exception:
        pass

    if stored_pwd == password:
        try:
            upgraded_hash = generate_password_hash(password, method='pbkdf2:sha256')
            update_user_password_by_id(user['id'], upgraded_hash)
            logger.info(f"Upgraded legacy plaintext password to secure hash for user '{username}'.")
        except Exception as ex:
            logger.warning(f"Could not upgrade password hash: {ex}")
        return user

    return None

def update_user_profile(user_id, first_name, last_name, email, profile_image):
    query = """
        UPDATE users 
        SET first_name = %s, last_name = %s, email = %s, profile_image = %s 
        WHERE id = %s
    """
    return query_db(query, (first_name, last_name, email, profile_image, user_id), commit=True)

def update_user_password(email, new_password):
    if not (new_password.startswith('pbkdf2:') or new_password.startswith('scrypt:')):
        pwd_hash = generate_password_hash(new_password, method='pbkdf2:sha256')
    else:
        pwd_hash = new_password
    query = "UPDATE users SET password = %s WHERE email = %s"
    return query_db(query, (pwd_hash, email), commit=True)

def update_user_password_by_id(user_id, new_password):
    if not (new_password.startswith('pbkdf2:') or new_password.startswith('scrypt:')):
        pwd_hash = generate_password_hash(new_password, method='pbkdf2:sha256')
    else:
        pwd_hash = new_password
    query = "UPDATE users SET password = %s WHERE id = %s"
    return query_db(query, (pwd_hash, user_id), commit=True)

def save_model_metrics(user_id, model_type, dataset_name, dataset_size_kb, vocab_size,
                       epochs, final_loss, final_accuracy, val_loss, val_accuracy,
                       history_json, model_filepath):
    query = """
        INSERT INTO model_metrics (
            user_id, model_type, dataset_name, dataset_size_kb, vocab_size,
            epochs, final_loss, final_accuracy, val_loss, val_accuracy,
            history_json, model_filepath
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    """
    return query_db(
        query,
        (user_id, model_type, dataset_name, dataset_size_kb, vocab_size,
         epochs, final_loss, final_accuracy, val_loss, val_accuracy,
         history_json, model_filepath),
        commit=True
    )

def get_latest_model_metrics(user_id=None):
    if user_id:
        return query_db(
            "SELECT * FROM model_metrics WHERE user_id = %s ORDER BY trained_at DESC LIMIT 1",
            (user_id,),
            one=True
        )
    return query_db(
        "SELECT * FROM model_metrics ORDER BY trained_at DESC LIMIT 1",
        one=True
    )

def get_all_model_metrics(user_id=None, limit=20):
    if user_id:
        return query_db(
            "SELECT * FROM model_metrics WHERE user_id = %s ORDER BY trained_at DESC LIMIT %s",
            (user_id, limit)
        )
    return query_db(
        "SELECT * FROM model_metrics ORDER BY trained_at DESC LIMIT %s",
        (limit,)
    )

def delete_model_metric(metric_id, user_id=None):
    if user_id:
        query = "DELETE FROM model_metrics WHERE id = %s AND (user_id = %s OR user_id IS NULL)"
        return query_db(query, (metric_id, user_id), commit=True)
    else:
        query = "DELETE FROM model_metrics WHERE id = %s"
        return query_db(query, (metric_id,), commit=True)

def delete_user_profile_image(user_id):
    query = "UPDATE users SET profile_image = 'profile_images/default.png' WHERE id = %s"
    return query_db(query, (user_id,), commit=True)

def save_evaluation_result(user_id, ref_filename, student_filename, score,
                           similarity_pct, keyword_coverage_pct, completeness_score, feedback):
    query = """
        INSERT INTO evaluation_history (
            user_id, ref_filename, student_filename, score,
            similarity_pct, keyword_coverage_pct, completeness_score, feedback
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
    """
    return query_db(
        query,
        (user_id, ref_filename, student_filename, score,
         similarity_pct, keyword_coverage_pct, completeness_score, feedback),
        commit=True
    )

def get_user_evaluations(user_id, limit=20):
    return query_db(
        "SELECT * FROM evaluation_history WHERE user_id = %s ORDER BY evaluated_at DESC LIMIT %s",
        (user_id, limit)
    )
