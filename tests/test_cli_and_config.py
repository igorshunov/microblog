import pytest
from sqlalchemy import func, select

import config
from app import create_app
from app.extensions import db
from app.models import Message, Post, User


def test_seed_creates_demo_user_with_sample_data(app):
    runner = app.test_cli_runner()
    result = runner.invoke(
        args=["seed"], env={"DEMO_USER": "student", "DEMO_PASSWORD": "Str0ng-pass"}
    )
    assert result.exit_code == 0
    assert "Demo user created: student" in result.output
    assert "Str0ng-pass" not in result.output  # a password given by the operator is not echoed

    demo = db.session.scalar(select(User).where(User.username == "student"))
    assert demo.check_password("Str0ng-pass")
    assert db.session.scalar(select(func.count(User.id))) == 5
    assert db.session.scalar(select(func.count(Post.id))) > 10
    assert demo.followers_count() > 0 and demo.following_count() > 0
    assert demo.unread_message_count() == 2
    assert db.session.scalar(select(func.count(Message.id))) == 3


def test_seed_generates_and_prints_a_random_password(app):
    result = app.test_cli_runner().invoke(args=["seed"])
    assert result.exit_code == 0
    line = next(line for line in result.output.splitlines() if line.startswith("Demo user created"))
    username, password = line.removeprefix("Demo user created: ").split(" / ")
    assert username == "demo" and len(password) >= 12
    demo = db.session.scalar(select(User).where(User.username == "demo"))
    assert demo.check_password(password)


def test_seed_is_idempotent(app):
    runner = app.test_cli_runner()
    runner.invoke(args=["seed"])
    users, posts = (db.session.scalar(select(func.count(m.id))) for m in (User, Post))
    again = runner.invoke(args=["seed"])
    assert "already exists" in again.output
    assert db.session.scalar(select(func.count(User.id))) == users
    assert db.session.scalar(select(func.count(Post.id))) == posts


def test_production_requires_a_secret_key(monkeypatch):
    monkeypatch.setattr(config.ProductionConfig, "SECRET_KEY", None)
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        create_app(config.ProductionConfig)


def test_unknown_environment_name_is_rejected():
    with pytest.raises(RuntimeError, match="APP_ENV"):
        config.config_for_env("staging")
    assert config.config_for_env("testing") is config.TestingConfig


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("postgres://u:p@h/db", "postgresql+psycopg://u:p@h/db"),
        ("postgresql://u:p@h/db", "postgresql+psycopg://u:p@h/db"),
        ("postgresql+psycopg://u:p@h/db", "postgresql+psycopg://u:p@h/db"),
        ("sqlite:///x.db", "sqlite:///x.db"),
        ("", None),
        (None, None),
    ],
)
def test_database_url_is_normalised_for_psycopg(url, expected):
    assert config.normalize_database_url(url) == expected


def test_blank_environment_values_count_as_unset(monkeypatch):
    monkeypatch.setenv("POSTS_PER_PAGE", "")
    monkeypatch.setenv("MAIL_SERVER", "  ")
    assert config.env_int("POSTS_PER_PAGE", 10) == 10
    assert config.env_str("MAIL_SERVER") is None
    monkeypatch.setenv("POSTS_PER_PAGE", "25")
    assert config.env_int("POSTS_PER_PAGE", 10) == 25


def test_comma_separated_lists(monkeypatch):
    monkeypatch.setenv("ADMINS", " a@example.com, ,b@example.com ")
    monkeypatch.setenv("TRUSTED_HOSTS", "")
    assert config.env_list("ADMINS") == ["a@example.com", "b@example.com"]
    assert config.env_list("TRUSTED_HOSTS") == []


def test_internal_service_name_passes_trusted_hosts_check():
    """Regression found on the live server 2026-12-03.

    With TRUSTED_HOSTS set to the public name only, the mcp container calling
    http://web:8000/api got 400. Compose now adds `web`; the check ignores the port.
    """
    from tests.conftest import EnglishTestConfig

    class HostsConfig(EnglishTestConfig):
        TRUSTED_HOSTS = ["igorcollege1.vps.webdock.cloud", "web"]

    client = create_app(HostsConfig).test_client()
    assert client.get("/api/me", headers={"Host": "web:8000"}).status_code == 401
    public = {"Host": "igorcollege1.vps.webdock.cloud"}
    assert client.get("/api/me", headers=public).status_code == 401
    assert client.get("/api/me", headers={"Host": "evil.example"}).status_code == 400
