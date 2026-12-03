import pytest
from sqlalchemy.dialects import postgresql

from app.search import LikeSearch, PostgresFullTextSearch, escape_like, get_backend


def compiled(query):
    return str(query.compile(dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True}))


def test_sqlite_uses_the_like_fallback(app):
    assert isinstance(get_backend(), LikeSearch)


def test_postgresql_dialect_uses_full_text_search(app):
    backend = get_backend("postgresql")
    assert isinstance(backend, PostgresFullTextSearch)
    sql = compiled(backend.posts_query("flask"))
    assert "to_tsvector('russian'::regconfig, posts.body)" in sql
    assert "plainto_tsquery('russian'::regconfig, 'flask')" in sql
    assert "@@" in sql and "ts_rank" in sql


def test_user_input_is_never_inlined_into_postgres_sql(app):
    backend = PostgresFullTextSearch()
    query = backend.posts_query("x'); DROP TABLE posts; --")
    assert "DROP TABLE" not in str(query)  # it is a bound parameter, not SQL text


@pytest.mark.parametrize("name", ["russian; DROP TABLE posts", "Robert'--", "", "a" * 40])
def test_invalid_text_search_config_is_rejected(name):
    with pytest.raises(ValueError):
        PostgresFullTextSearch(name)


def test_escape_like():
    assert escape_like(r"50%_off\now") == r"50\%\_off\\now"
