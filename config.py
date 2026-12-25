import os
from pathlib import Path
import tempfile
from urllib.parse import quote_plus
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


def build_database_uri() -> str:
    """Build SQLAlchemy database URI from environment variables."""
    for env_key in ("DATABASE_URL", "POSTGRES_URL"):
        explicit_url = os.getenv(env_key, "").strip()
        if explicit_url:
            if explicit_url.startswith("postgres://"):
                explicit_url = explicit_url.replace("postgres://", "postgresql://", 1)
            return explicit_url

    use_sqlite = os.getenv("USE_SQLITE", "false").lower() == "true"
    is_vercel_remote = bool(os.getenv("VERCEL")) and os.getenv("VERCEL_ENV") != "development"
    mysql_host = os.getenv("MYSQL_HOST", "").strip()
    no_external_mysql = mysql_host in ("", "127.0.0.1", "localhost")
    if use_sqlite or (is_vercel_remote and no_external_mysql):
        db_dir = Path(tempfile.gettempdir()) if os.getenv("VERCEL") else BASE_DIR
        db_name = "intelliview.db" if os.getenv("VERCEL") else "intelliview_dev.db"
        db_path = db_dir / db_name
        return f"sqlite:///{db_path.as_posix()}"

    user = os.getenv("MYSQL_USER", "root")
    password = quote_plus(os.getenv("MYSQL_PASSWORD", ""))
    host = os.getenv("MYSQL_HOST", "127.0.0.1")
    port = os.getenv("MYSQL_PORT", "3306")
    database = os.getenv("MYSQL_DATABASE", "intelliview_ai")
    return f"mysql+pymysql://{user}:{password}@{host}:{port}/{database}?charset=utf8mb4"


def build_upload_folder() -> str:
    """Use writable /tmp storage on Vercel serverless; local uploads folder otherwise."""
    if os.getenv("VERCEL"):
        return str(Path(tempfile.gettempdir()) / "intelliview_uploads")
    return str(BASE_DIR / "uploads")


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-change-this-secret-key-in-production")
    SQLALCHEMY_DATABASE_URI = build_database_uri()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
        "pool_recycle": 280,
    }

    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
    GEMINI_FALLBACK_MODELS = os.getenv(
        "GEMINI_FALLBACK_MODELS",
        "gemini-3.1-flash-lite,gemini-3-flash-preview,gemini-flash-lite-latest,gemini-3.5-flash-lite",
    ).strip()
    GEMINI_TIMEOUT_SECONDS = int(os.getenv("GEMINI_TIMEOUT_SECONDS", "45"))

    UPLOAD_FOLDER = build_upload_folder()
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024  # 5 MB
    ALLOWED_EXTENSIONS = {"pdf"}

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.getenv("SESSION_COOKIE_SECURE", "false").lower() == "true"
    PERMANENT_SESSION_LIFETIME = 60 * 60 * 24 * 7  # 7 days

    WTF_CSRF_ENABLED = True
    AI_RATE_LIMIT_REQUESTS = int(os.getenv("AI_RATE_LIMIT_REQUESTS", "25"))
    AI_RATE_LIMIT_WINDOW_SECONDS = int(os.getenv("AI_RATE_LIMIT_WINDOW_SECONDS", "60"))


class DevelopmentConfig(Config):
    DEBUG = True


class ProductionConfig(Config):
    DEBUG = False
    SESSION_COOKIE_SECURE = os.getenv("SESSION_COOKIE_SECURE", "true").lower() == "true"


class TestingConfig(Config):
    TESTING = True
    WTF_CSRF_ENABLED = False
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    SQLALCHEMY_ENGINE_OPTIONS = {}
    AI_RATE_LIMIT_REQUESTS = 1000


config_map = {
    "development": DevelopmentConfig,
    "production": ProductionConfig,
    "testing": TestingConfig,
}
