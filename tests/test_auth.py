import re

import pytest
from sqlalchemy import select

from app.extensions import db, mail
from app.models import User
from tests.conftest import PASSWORD

REGISTER = {
    "username": "newbie",
    "email": "Newbie@Example.com",
    "password": PASSWORD,
    "password2": PASSWORD,
}


def test_anonymous_user_is_redirected_to_login(client):
    response = client.get("/")
    assert response.status_code == 302
    assert "/auth/login?next=%2F" in response.headers["Location"]


def test_register_creates_user_with_hashed_password(client):
    response = client.post("/auth/register", data=REGISTER)
    assert response.status_code == 302
    user = db.session.scalar(select(User).where(User.username == "newbie"))
    assert user.email == "newbie@example.com"
    assert user.password_hash != PASSWORD and user.check_password(PASSWORD)


@pytest.mark.parametrize(
    ("override", "message"),
    [
        ({"username": "alice"}, "Please use a different username."),
        ({"email": "ALICE@example.com"}, "Please use a different email address."),
        ({"password2": "different"}, "Field must be equal to password."),
        ({"password": "short", "password2": "short"}, "Field must be between 8 and 128"),
        ({"email": "not-an-email"}, "Invalid email address."),
    ],
)
def test_register_validation(client, alice, override, message):
    response = client.post("/auth/register", data={**REGISTER, **override})
    assert response.status_code == 200
    assert message in response.get_data(as_text=True)
    assert db.session.scalar(select(User).where(User.username == "newbie")) is None


def test_login_success_and_logout(client, alice, login):
    response = login("alice")
    assert "Hi, alice!" in response.get_data(as_text=True)
    assert client.post("/auth/logout").status_code == 302
    assert client.get("/").status_code == 302


def test_logout_requires_post(client, alice, login):
    login("alice")
    assert client.get("/auth/logout").status_code == 405


@pytest.mark.parametrize(("username", "password"), [("alice", "wrong"), ("nobody", PASSWORD)])
def test_login_failure(client, alice, login, username, password):
    response = login(username, password)
    assert "Invalid username or password" in response.get_data(as_text=True)
    assert client.get("/").status_code == 302


def test_login_redirects_to_next_page(client, alice):
    response = client.post(
        "/auth/login?next=/explore", data={"username": "alice", "password": PASSWORD}
    )
    assert response.headers["Location"] == "/explore"


@pytest.mark.parametrize("target", ["https://evil.example", "//evil.example", "/\\evil.example"])
def test_login_ignores_external_next_page(client, alice, target):
    response = client.post(
        "/auth/login",
        query_string={"next": target},
        data={"username": "alice", "password": PASSWORD},
    )
    assert response.headers["Location"] == "/index"


def test_password_reset_flow(client, alice):
    with mail.record_messages() as outbox:
        response = client.post("/auth/reset_password_request", data={"email": "ALICE@example.com"})
    assert response.status_code == 302
    assert len(outbox) == 1
    assert outbox[0].recipients == ["alice@example.com"]
    link = re.search(r"http://localhost(/auth/reset_password/\S+)", outbox[0].body).group(1)

    assert client.get(link).status_code == 200
    new = {"password": "a-new-password", "password2": "a-new-password"}
    assert client.post(link, data=new).status_code == 302
    assert db.session.get(User, alice.id).check_password("a-new-password")
    assert client.get(link).status_code == 302  # the link works only once


def test_password_reset_request_does_not_reveal_unknown_emails(client):
    with mail.record_messages() as outbox:
        response = client.post("/auth/reset_password_request", data={"email": "ghost@example.com"})
    assert response.status_code == 302
    assert outbox == []


def test_password_reset_with_invalid_token(client):
    response = client.get("/auth/reset_password/garbage", follow_redirects=True)
    assert "invalid or has expired" in response.get_data(as_text=True)


def test_forms_are_protected_by_csrf(csrf_app):
    client = csrf_app.test_client()
    response = client.post("/auth/register", data=REGISTER, headers={"Accept": "text/html"})
    assert response.status_code == 400
    assert "Bad Request" in response.get_data(as_text=True)
    assert db.session.scalar(select(User)) is None
