"""Application configuration and environment settings."""

import os
from pathlib import Path
from cryptography.fernet import Fernet
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BASE_DIR.parent
STORAGE_DIR = BASE_DIR / "storage"
ORIGINALS_DIR = STORAGE_DIR / "originals"
BACKUPS_DIR = STORAGE_DIR / "backups"
GENERATED_DIR = STORAGE_DIR / "generated"

for _d in (STORAGE_DIR, ORIGINALS_DIR, BACKUPS_DIR, GENERATED_DIR):
    _d.mkdir(parents=True, exist_ok=True)

load_dotenv(BASE_DIR / ".env")

_RAW_DB_URL = os.getenv("DATABASE_URL", f"sqlite:///{(BASE_DIR / 'chitposter.db').as_posix()}")
if _RAW_DB_URL.startswith("postgres://"):
    _RAW_DB_URL = _RAW_DB_URL.replace("postgres://", "postgresql://", 1)
DATABASE_URL = _RAW_DB_URL
JWT_SECRET = os.getenv("JWT_SECRET", "chitposter-dev-jwt-secret-change-in-production-2026")
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_HOURS = int(os.getenv("JWT_EXPIRE_HOURS", "24"))

# Encryption key for WhatsApp access tokens and sensitive credentials
_ENV_FERNET_KEY = os.getenv("ENCRYPTION_KEY")
_KEY_FILE = BASE_DIR / ".encryption.key"


def get_encryption_key() -> bytes:
    if _ENV_FERNET_KEY:
        return _ENV_FERNET_KEY.encode("utf-8")
    if _KEY_FILE.exists():
        return _KEY_FILE.read_bytes().strip()
    key = Fernet.generate_key()
    _KEY_FILE.write_bytes(key)
    return key


DEFAULT_ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "admin")
DEFAULT_ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "ChitAdmin@2026")
DEFAULT_TIMEZONE = os.getenv("APP_TIMEZONE", "Asia/Kolkata")
WHATSAPP_GRAPH_API_VERSION = os.getenv("WHATSAPP_GRAPH_API_VERSION", "v21.0")
CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000",
    ).split(",")
    if origin.strip()
]
