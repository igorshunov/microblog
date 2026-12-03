"""Export the PostgreSQL DDL of all models to docs/schema.sql.

uv run python scripts/export_schema.py            # rewrite docs/schema.sql
uv run python scripts/export_schema.py --check    # exit 1 if the file is out of date
"""

import sys
from pathlib import Path

from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateIndex, CreateTable

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import models  # noqa: E402
from app.extensions import db  # noqa: E402

TARGET = ROOT / "docs" / "schema.sql"
HEADER = """\
-- Microblog database schema (PostgreSQL 16).
-- Generated from the SQLAlchemy models by scripts/export_schema.py - do not edit by hand.
-- The same structure is created by the Alembic migrations in migrations/versions/."""


def render_schema():
    dialect = postgresql.dialect()
    parts = [HEADER]
    for table in db.metadata.sorted_tables:
        parts.append(str(CreateTable(table).compile(dialect=dialect)).strip() + ";")
        for index in sorted(table.indexes, key=lambda i: i.name):
            parts.append(str(CreateIndex(index).compile(dialect=dialect)).strip() + ";")
    parts.append("-- Full-text search index used by app/search.py on PostgreSQL.")
    parts.append(models.FTS_INDEX_SQL + ";")
    text = "\n\n".join(parts).expandtabs(4)
    return "\n".join(line.rstrip() for line in text.splitlines()) + "\n"


def main(argv):
    schema = render_schema()
    if "--check" in argv:
        return 0 if TARGET.read_text(encoding="utf-8") == schema else 1
    TARGET.write_text(schema, encoding="utf-8")
    print(f"Wrote {TARGET.relative_to(ROOT)} ({len(schema.splitlines())} lines)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
