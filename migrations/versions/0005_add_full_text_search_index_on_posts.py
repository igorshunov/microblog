"""add full text search index on posts

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-03 23:06:43.552096

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '0005'
down_revision = '0004'
branch_labels = None
depends_on = None


FTS_INDEX = "ix_posts_body_fts"


def upgrade():
    # to_tsvector / GIN exist only in PostgreSQL; SQLite uses the LIKE fallback.
    if op.get_bind().dialect.name == "postgresql":
        op.execute(
            f"CREATE INDEX IF NOT EXISTS {FTS_INDEX} ON posts "
            "USING gin (to_tsvector('russian', body))"
        )


def downgrade():
    if op.get_bind().dialect.name == "postgresql":
        op.execute(f"DROP INDEX IF EXISTS {FTS_INDEX}")
