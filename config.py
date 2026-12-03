"""Application configuration. Every setting comes from environment variables."""

import os
from pathlib import Path

from dotenv import load_dotenv

basedir = Path(__file__).resolve().parent
load_dotenv(basedir / ".env")

DEV_SECRET_KEY = "dev-only-insecure-secret-key-do-not-use-in-production"


def env_bool(name, default=False):
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def normalize_database_url(url):
    """Make postgres:// style URLs usable with the psycopg 3 driver."""
    if not url:
        return None
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix) :]
    return url


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY")
    SQLALCHEMY_DATABASE_URI = normalize_database_url(os.environ.get("DATABASE_URL")) or (
        "sqlite:///" + str(basedir / "app.db")
    )
    MAIL_SERVER = os.environ.get("MAIL_SERVER")
    MAIL_PORT = int(os.environ.get("MAIL_PORT") or 25)
    MAIL_USE_TLS = env_bool("MAIL_USE_TLS")
    MAIL_USE_SSL = env_bool("MAIL_USE_SSL")
    MAIL_USERNAME = os.environ.get("MAIL_USERNAME")
    MAIL_PASSWORD = os.environ.get("MAIL_PASSWORD")
    MAIL_DEFAULT_SENDER = os.environ.get("MAIL_DEFAULT_SENDER") or "Microblog <noreply@localhost>"
    MAIL_ASYNC = env_bool("MAIL_ASYNC", True)
    ADMINS = [a.strip() for a in os.environ.get("ADMINS", "").split(",") if a.strip()]
    LANGUAGES = ["ru", "en"]
    BABEL_DEFAULT_LOCALE = os.environ.get("DEFAULT_LOCALE", "ru")
    BABEL_DEFAULT_TIMEZONE = os.environ.get("TIMEZONE", "Europe/Moscow")
    LOG_DIR = os.environ.get("LOG_DIR") or str(basedir / "logs")
    LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO").upper()
    LOG_MAX_BYTES = int(os.environ.get("LOG_MAX_BYTES", 1_000_000))
    LOG_BACKUP_COUNT = int(os.environ.get("LOG_BACKUP_COUNT", 10))
    PROXY_FIX_HOPS = int(os.environ.get("PROXY_FIX_HOPS", 0))
    SEARCH_FTS_CONFIG = os.environ.get("SEARCH_FTS_CONFIG", "russian")
    POSTS_PER_PAGE = int(os.environ.get("POSTS_PER_PAGE", 10))
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = env_bool("SESSION_COOKIE_SECURE", False)

    @classmethod
    def validate(cls):
        """Hook for configuration checks; raises RuntimeError on a bad setup."""


class DevelopmentConfig(Config):
    SECRET_KEY = Config.SECRET_KEY or DEV_SECRET_KEY


class ProductionConfig(Config):
    @classmethod
    def validate(cls):
        if not cls.SECRET_KEY:
            raise RuntimeError("SECRET_KEY environment variable must be set in production")


class TestingConfig(Config):
    TESTING = True
    SECRET_KEY = "testing-secret-key-not-for-production-0123456789"
    SQLALCHEMY_DATABASE_URI = "sqlite://"
    WTF_CSRF_ENABLED = False
    MAIL_SERVER = "localhost"
    MAIL_SUPPRESS_SEND = True
    MAIL_ASYNC = False


CONFIGS = {
    "development": DevelopmentConfig,
    "production": ProductionConfig,
    "testing": TestingConfig,
}


def config_for_env(name=None):
    name = name or os.environ.get("APP_ENV", "development")
    try:
        return CONFIGS[name]
    except KeyError:
        raise RuntimeError(f"Unknown APP_ENV value: {name!r}") from None
