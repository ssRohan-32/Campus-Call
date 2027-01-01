import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
ROOT_DIR = BASE_DIR.parent

load_dotenv(ROOT_DIR / ".env")
load_dotenv(BASE_DIR / ".env", override=True)


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-insecure-fallback-secret-key")

    # External Cryptographic Keys (stored strictly outside PostgreSQL via .env)
    # Asymmetric RSA-2048 KEK keypair protects private keys stored in PostgreSQL (zero symmetric encryption!)
    CRYPTO_KEK_RSA_PUB_B64 = os.getenv("CRYPTO_KEK_RSA_PUB_B64", "")
    CRYPTO_KEK_RSA_PRIV_B64 = os.getenv("CRYPTO_KEK_RSA_PRIV_B64", "")
    CRYPTO_HMAC_KEY_HEX = os.getenv("CRYPTO_HMAC_KEY_HEX", "")
    CRYPTO_BLIND_INDEX_KEY_HEX = os.getenv("CRYPTO_BLIND_INDEX_KEY_HEX", "")

    # Password Hashing Policy (custom PBKDF2-HMAC-SHA256)
    PBKDF2_ITERATIONS = int(os.getenv("PBKDF2_ITERATIONS", "600000"))

    # Session & Cookie Security (custom ECDSA-P256 tokens + refresh rotation)
    ACCESS_TOKEN_TTL_SECONDS = int(os.getenv("ACCESS_TOKEN_TTL_SECONDS", "900"))       # 15 min
    REFRESH_TOKEN_TTL_SECONDS = int(os.getenv("REFRESH_TOKEN_TTL_SECONDS", "604800"))  # 7 days
    COOKIE_SECURE = os.getenv("COOKIE_SECURE", "false").lower() in {"true", "1", "yes"}
    COOKIE_SAMESITE = os.getenv("COOKIE_SAMESITE", "Lax")

    # Two-Factor Authentication (RFC 6238 TOTP)
    TOTP_ISSUER = os.getenv("TOTP_ISSUER", "CampusCall (BRACU)")
    LOGIN_CHALLENGE_TTL_SECONDS = int(os.getenv("LOGIN_CHALLENGE_TTL_SECONDS", "300"))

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
