"""Application configuration. Every setting comes from environment variables."""

import os
from pathlib import Path

from dotenv import load_dotenv

basedir = Path(__file__).resolve().parent
load_dotenv(basedir / ".env")

# Development fallback only: ProductionConfig refuses to start without SECRET_KEY
# from the environment.
DEV_SECRET_KEY = "dev-only-insecure-secret-key-do-not-use-in-production"  # nosec B105


def env_str(name, default=None):
    """Like os.environ.get, but a blank value counts as unset (docker compose passes '')."""
    value = os.environ.get(name, "").strip()
    return value or default


def env_bool(name, default=False):
    value = env_str(name)
    if value is None:
        return default
    return value.lower() in {"1", "true", "yes", "on"}


def env_list(name):
    """Comma-separated variable -> list of non-empty strings."""
    return [item.strip() for item in (env_str(name) or "").split(",") if item.strip()]


def env_int(name, default):
    value = env_str(name)
    return int(value) if value is not None else default


def normalize_database_url(url):
    """Make postgres:// style URLs usable with the psycopg 3 driver."""
    if not url:
        return None
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix) :]
    return url


class Config:
    SECRET_KEY = env_str("SECRET_KEY")
    SQLALCHEMY_DATABASE_URI = normalize_database_url(env_str("DATABASE_URL")) or (
        "sqlite:///" + str(basedir / "app.db")
    )
    MAIL_SERVER = env_str("MAIL_SERVER")
    MAIL_PORT = env_int("MAIL_PORT", 25)
    MAIL_USE_TLS = env_bool("MAIL_USE_TLS")
    MAIL_USE_SSL = env_bool("MAIL_USE_SSL")
    MAIL_USERNAME = env_str("MAIL_USERNAME")
    MAIL_PASSWORD = env_str("MAIL_PASSWORD")
    MAIL_DEFAULT_SENDER = env_str("MAIL_DEFAULT_SENDER", "Microblog <noreply@localhost>")
    MAIL_ASYNC = env_bool("MAIL_ASYNC", True)
    ADMINS = env_list("ADMINS")
    LANGUAGES = ["ru", "en"]
    BABEL_DEFAULT_LOCALE = env_str("DEFAULT_LOCALE", "ru")
    BABEL_DEFAULT_TIMEZONE = env_str("TIMEZONE", "Europe/Moscow")
    LOG_DIR = env_str("LOG_DIR", str(basedir / "logs"))
    LOG_LEVEL = env_str("LOG_LEVEL", "INFO").upper()
    LOG_MAX_BYTES = env_int("LOG_MAX_BYTES", 1_000_000)
    LOG_BACKUP_COUNT = env_int("LOG_BACKUP_COUNT", 10)
    PROXY_FIX_HOPS = env_int("PROXY_FIX_HOPS", 0)
    SEARCH_FTS_CONFIG = env_str("SEARCH_FTS_CONFIG", "russian")
    POSTS_PER_PAGE = env_int("POSTS_PER_PAGE", 10)
    # Public address of the MCP server shown in "AI agent access" (empty = <this site>/mcp).
    MCP_PUBLIC_URL = env_str("MCP_PUBLIC_URL")
    # Lifetime of API tokens created for AI agents on the profile page.
    MCP_TOKEN_TTL_DAYS = env_int("MCP_TOKEN_TTL_DAYS", 30)
    # Host names the site answers to (comma-separated); protects reset links from Host spoofing.
    TRUSTED_HOSTS = env_list("TRUSTED_HOSTS") or None
    SESSION_COOKIE_SAMESITE = "Lax"
    # The CSRF token and SameSite cookies protect the forms; the extra Referer check of strict
    # mode would reject browsers and proxies that strip the Referer header.
    WTF_CSRF_SSL_STRICT = False
    # Accounts whose username, e-mail and password cannot be changed (the shared demo login).
    PROTECTED_USERS = env_list("PROTECTED_USERS")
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
    SECRET_KEY = "testing-secret-key-not-for-production-0123456789"  # nosec B105 - test config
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
    name = name or env_str("APP_ENV", "development")
    try:
        return CONFIGS[name]
    except KeyError:
        raise RuntimeError(f"Unknown APP_ENV value: {name!r}") from None
