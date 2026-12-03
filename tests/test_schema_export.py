import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_export_script():
    spec = importlib.util.spec_from_file_location(
        "export_schema", ROOT / "scripts" / "export_schema.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_schema_sql_matches_the_models():
    """docs/schema.sql must be regenerated (scripts/export_schema.py) after model changes."""
    export = load_export_script()
    assert (ROOT / "docs" / "schema.sql").read_text(encoding="utf-8") == export.render_schema()


def test_schema_sql_covers_every_table_with_keys_and_indexes():
    schema = (ROOT / "docs" / "schema.sql").read_text(encoding="utf-8")
    for table in ("users", "posts", "followers", "messages", "notifications"):
        assert f"CREATE TABLE {table} (" in schema
    assert schema.count("FOREIGN KEY") == 6
    assert "CREATE UNIQUE INDEX ix_users_username" in schema
    assert "USING gin (to_tsvector('russian', body))" in schema
