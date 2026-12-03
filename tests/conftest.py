import pytest
from flask.testing import FlaskClient
from flask_babel import refresh

from app import create_app
from app.extensions import db
from app.models import Post, User
from config import TestingConfig

PASSWORD = "password123"


class EnglishTestConfig(TestingConfig):
    """In-memory SQLite, English UI (the production default is Russian), 3 posts per page."""

    BABEL_DEFAULT_LOCALE = "en"
    POSTS_PER_PAGE = 3


class CsrfTestConfig(EnglishTestConfig):
    WTF_CSRF_ENABLED = True


class FreshLocaleClient(FlaskClient):
    """Flask-Babel caches the locale per app context. The fixtures keep one app context
    open for the whole test, so drop the cache before every request, as production does."""

    def open(self, *args, **kwargs):
        refresh()
        return super().open(*args, **kwargs)


def build_app(config_class):
    app = create_app(config_class)
    app.test_client_class = FreshLocaleClient
    with app.app_context():
        db.create_all()
    return app


@pytest.fixture
def app():
    app = build_app(EnglishTestConfig)
    with app.app_context():
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def csrf_app():
    app = build_app(CsrfTestConfig)
    with app.app_context():
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def make_user(app):
    def factory(username, password=PASSWORD, **extra):
        extra.setdefault("email", f"{username}@example.com")
        user = User(username=username, **extra)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        return user

    return factory


@pytest.fixture
def make_post(app):
    def factory(author, body="hello", timestamp=None):
        post = Post(body=body, author=author)
        if timestamp is not None:
            post.timestamp = timestamp
        db.session.add(post)
        db.session.commit()
        return post

    return factory


@pytest.fixture
def alice(make_user):
    return make_user("alice")


@pytest.fixture
def bob(make_user):
    return make_user("bob")


@pytest.fixture
def login(client):
    """Log `username` in through the real login form."""

    def do_login(username, password=PASSWORD):
        return client.post(
            "/auth/login",
            data={"username": username, "password": password},
            follow_redirects=True,
        )

    return do_login


@pytest.fixture
def bearer(app):
    """Return `Authorization: Bearer` headers for a user (issues a fresh API token)."""

    def headers_for(user):
        token = user.get_token()
        db.session.commit()
        return {"Authorization": f"Bearer {token}"}

    return headers_for


@pytest.fixture
def anyio_backend():
    """Async tests (MCP layer) run on asyncio only; trio is not installed."""
    return "asyncio"
