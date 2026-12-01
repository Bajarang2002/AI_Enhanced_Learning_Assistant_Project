import os
from dotenv import load_dotenv

_env_path = os.path.join(os.path.dirname(__file__), '.env')
if os.path.exists(_env_path):
    load_dotenv(dotenv_path=_env_path, override=True)
else:
    load_dotenv(override=True)

SECRET_KEY = os.environ.get('SECRET_KEY', 'learning_assistant_fastapi_secret_key_2026_secured')
JWT_SECRET_KEY = os.environ.get('JWT_SECRET_KEY', 'ai_learning_assistant_jwt_super_secret_2026_key_#889!')
JWT_ALGORITHM = 'HS256'
DEFAULT_EXPIRATION_SECONDS = 86400  # 24 Hours

PG_HOST = os.environ.get('PG_HOST', 'localhost')
PG_PORT = os.environ.get('PG_PORT', '5432')
PG_USER = os.environ.get('PG_USER', 'postgres')
PG_PASSWORD = os.environ.get('PG_PASSWORD', 'root')
PG_DATABASE = os.environ.get('PG_DATABASE', 'learning_assistant_db')
DATABASE_URL = os.environ.get('DATABASE_URL', '')

MAIL_SERVER = os.environ.get('MAIL_SERVER', 'smtp.gmail.com').strip()
MAIL_PORT = int(os.environ.get('MAIL_PORT', 587))
MAIL_USE_TLS = os.environ.get('MAIL_USE_TLS', 'True').lower() in ('true', '1', 't')
MAIL_USERNAME = os.environ.get('MAIL_USERNAME', '').strip()
MAIL_PASSWORD = os.environ.get('MAIL_PASSWORD', '').strip()
MAIL_DEFAULT_SENDER = os.environ.get('MAIL_DEFAULT_SENDER', '').strip() or MAIL_USERNAME

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PARENT_DIR = os.path.dirname(BASE_DIR)

# Static dir with parent fallback
STATIC_DIR = os.path.join(BASE_DIR, "static")
if not os.path.exists(STATIC_DIR) and os.path.exists(os.path.join(PARENT_DIR, "static")):
    STATIC_DIR = os.path.join(PARENT_DIR, "static")

UPLOAD_FOLDER = os.path.join(STATIC_DIR, "uploads")
PROFILE_FOLDER = os.path.join(STATIC_DIR, "profile_images")

# Models dir with parent fallback
MODELS_DIR = os.path.join(BASE_DIR, "models")
if not os.path.exists(MODELS_DIR) and os.path.exists(os.path.join(PARENT_DIR, "models")):
    MODELS_DIR = os.path.join(PARENT_DIR, "models")

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(PROFILE_FOLDER, exist_ok=True)
os.makedirs(MODELS_DIR, exist_ok=True)
