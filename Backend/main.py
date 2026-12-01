import os
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
import nltk

from config import STATIC_DIR, UPLOAD_FOLDER, PROFILE_FOLDER
from db import init_db
from routers import auth, profile, training, metrics, questions, evaluation

# Configure logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Check NLTK resources safely
    for pkg, category in [
        ('punkt', 'tokenizers'),
        ('averaged_perceptron_tagger', 'taggers'),
        ('wordnet', 'corpora')
    ]:
        try:
            nltk.data.find(f'{category}/{pkg}')
        except (LookupError, Exception):
            pass

    # Initialize Database tables
    try:
        init_db()
        logger.info("Database initialized successfully.")
    except Exception as e:
        logger.warning(f"Database initialization warning on startup: {e}")

    yield

    logger.info("Shutting down AI-Enhanced Learning Assistant Backend.")


app = FastAPI(
    title="AI-Enhanced Learning Assistant API",
    description="High-performance FastAPI backend for RNN/LSTM learning assessment and evaluation platform.",
    version="2.0.0",
    lifespan=lifespan
)

# CORS Configuration for Angular frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:4200",
        "http://127.0.0.1:4200",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
        "*"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static folder for profile images, uploads, and assets
os.makedirs(STATIC_DIR, exist_ok=True)
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(PROFILE_FOLDER, exist_ok=True)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

# Include Routers
app.include_router(auth.router)
app.include_router(profile.router)
app.include_router(training.router)
app.include_router(metrics.router)
app.include_router(questions.router)
app.include_router(evaluation.router)


@app.get("/")
@app.get("/api")
def root():
    return {
        "name": "AI-Enhanced Learning Assistant API",
        "status": "Online",
        "version": "2.0.0",
        "docs_url": "/docs"
    }


@app.get("/api/health")
def health_check():
    return {"status": "healthy", "service": "fastapi_backend"}


if __name__ == "__main__":
    import uvicorn
    print("=" * 60)
    print("AI-Enhanced Learning Assistant - FastAPI Backend")
    print("Starting server on http://localhost:8000 ...")
    print("Swagger Documentation: http://localhost:8000/docs")
    print("=" * 60)
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
