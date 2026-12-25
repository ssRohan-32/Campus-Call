import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
ROOT_DIR = BASE_DIR.parent

# Load root .env first, then backend/.env if present
load_dotenv(ROOT_DIR / ".env")
load_dotenv(BASE_DIR / ".env", override=True)


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-insecure-fallback-secret-key")
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", SECRET_KEY)
    JWT_EXPIRES_HOURS = int(os.getenv("JWT_EXPIRES_HOURS", "24"))

    DATABASE_URL = os.getenv(
        "DATABASE_URL",
        "postgresql://campuscall:campuscall_dev_pw@127.0.0.1:5432/campuscall",
    )

    UPLOAD_FOLDER = str(
        Path(os.getenv("UPLOAD_FOLDER", "uploads"))
        if Path(os.getenv("UPLOAD_FOLDER", "uploads")).is_absolute()
        else BASE_DIR / os.getenv("UPLOAD_FOLDER", "uploads")
    )
    MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "5"))
    MAX_CONTENT_LENGTH = MAX_UPLOAD_MB * 1024 * 1024

    ALLOWED_UPLOAD_EXTENSIONS = {
        "png", "jpg", "jpeg", "webp", "gif", "pdf", "txt", "doc", "docx", "zip"
    }
    ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "gif"}

    CORS_ORIGINS = [
        origin.strip()
        for origin in os.getenv(
            "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
        ).split(",")
        if origin.strip()
    ]

    DEFAULT_PAGE_SIZE = 12
    MAX_PAGE_SIZE = 100
    FLASK_ENV = os.getenv("FLASK_ENV", "development")
    DEBUG = os.getenv("FLASK_DEBUG", "0") == "1"
