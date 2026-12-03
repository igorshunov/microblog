"""Pluggable full-text search over posts (replaces the tutorial's Elasticsearch).

* PostgreSQL: to_tsvector / plainto_tsquery, served by a GIN index (migration 0005).
* Anything else (SQLite in development and tests): case-insensitive LIKE fallback.

A backend only has to provide ``posts_query(text)`` returning a ``select(Post)``.
Add one for another database by registering it in ``BACKENDS``.
"""

import re
import sqlite3

from flask import current_app
from sqlalchemy import event, func, literal_column, select
from sqlalchemy.engine import Engine

from app.extensions import db
from app.models import Post

FTS_CONFIG_NAME = re.compile(r"^[a-z_]{1,32}$")


def escape_like(text):
    """Escape LIKE wildcards so user input is matched literally."""
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


class LikeSearch:
    """Portable fallback: case-insensitive substring match."""

    name = "like"

    def posts_query(self, text):
        pattern = f"%{escape_like(text)}%"
        return (
            select(Post)
            .where(Post.body.ilike(pattern, escape="\\"))
            .order_by(Post.timestamp.desc())
        )


class PostgresFullTextSearch:
    """PostgreSQL text search with stemming, ranked by ts_rank."""

    name = "postgresql-fts"

    def __init__(self, fts_config="russian"):
        if not FTS_CONFIG_NAME.match(fts_config):
            raise ValueError(f"Invalid text search configuration name: {fts_config!r}")
        # Validated above, so inlining the literal is safe; it must be a literal
        # (not a bind parameter) for the planner to match the GIN expression index.
        self.regconfig = literal_column(f"'{fts_config}'::regconfig")

    def posts_query(self, text):
        vector = func.to_tsvector(self.regconfig, Post.body)
        query = func.plainto_tsquery(self.regconfig, text)
        return (
            select(Post)
            .where(vector.op("@@")(query))
            .order_by(func.ts_rank(vector, query).desc(), Post.timestamp.desc())
        )


BACKENDS = {"postgresql": lambda config: PostgresFullTextSearch(config["SEARCH_FTS_CONFIG"])}


def get_backend(dialect_name=None):
    dialect_name = dialect_name or db.engine.dialect.name
    factory = BACKENDS.get(dialect_name, lambda config: LikeSearch())
    return factory(current_app.config)


def search_posts_query(text):
    return get_backend().posts_query(text.strip())


@event.listens_for(Engine, "connect")
def sqlite_unicode_lower(dbapi_connection, _connection_record):
    """SQLite's built-in lower() only handles ASCII; make it handle Cyrillic too."""
    if isinstance(dbapi_connection, sqlite3.Connection):
        dbapi_connection.create_function(
            "lower",
            1,
            lambda value: value.lower() if value is not None else None,
            deterministic=True,
        )
