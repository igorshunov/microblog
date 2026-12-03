"""The shared demo account keeps its published login details; small guards found in review."""

import pytest

from app.cli import seed_command
from app.extensions import db
from tests.conftest import PASSWORD


@pytest.fixture
def protect(app):
    app.config["PROTECTED_USERS"] = ["alice"]


def test_demo_username_cannot_be_changed_in_profile(client, alice, login, protect):
    login("alice")
    response = client.post("/edit_profile", data={"username": "mallory", "about_me": "hi"})
    assert b"username cannot be changed" in response.data
    db.session.refresh(alice)
    assert alice.username == "alice"


def test_demo_about_me_can_still_be_edited(client, alice, login, protect):
    login("alice")
    client.post("/edit_profile", data={"username": "alice", "about_me": "new text"})
    db.session.refresh(alice)
    assert alice.about_me == "new text"


@pytest.mark.parametrize("field", ["username", "email", "password"])
def test_api_refuses_login_changes_of_demo(client, alice, bearer, protect, field):
    data = {"username": "mallory", "email": "m@example.com", "password": "newpassword1"}
    url = f"/api/users/{alice.id}"
    response = client.put(url, json={field: data[field]}, headers=bearer(alice))
    assert response.status_code == 403
    db.session.refresh(alice)
    assert alice.username == "alice" and alice.check_password(PASSWORD)


def test_api_allows_about_me_of_demo(client, alice, bearer, protect):
    response = client.put(f"/api/users/{alice.id}", json={"about_me": "x"}, headers=bearer(alice))
    assert response.status_code == 200


def test_unprotected_user_can_still_rename(client, bob, bearer, protect):
    response = client.put(f"/api/users/{bob.id}", json={"username": "robert"}, headers=bearer(bob))
    assert response.status_code == 200


def test_seed_restores_published_demo_password(app, monkeypatch):
    monkeypatch.setenv("DEMO_USER", "demo")
    monkeypatch.setenv("DEMO_PASSWORD", "published-pass")
    runner = app.test_cli_runner()
    runner.invoke(seed_command)
    from app.models import User

    demo = db.session.scalar(db.select(User).where(User.username == "demo"))
    demo.set_password("changed-by-someone")
    db.session.commit()
    result = runner.invoke(seed_command)
    assert "password restored" in result.output
    db.session.refresh(demo)
    assert demo.check_password("published-pass")


def test_message_to_self_is_refused_on_site(client, alice, login):
    login("alice")
    response = client.post("/send_message/alice", data={"message": "me"}, follow_redirects=True)
    assert b"cannot send a message to yourself" in response.data
    sent = db.session.scalars(alice.messages_sent.select()).all()
    assert sent == []


def test_message_to_self_is_refused_by_api(client, alice, bearer):
    url = f"/api/users/{alice.id}/messages"
    response = client.post(url, json={"body": "me"}, headers=bearer(alice))
    assert response.status_code == 400


def test_page_beyond_the_last_is_404(client, alice, login):
    login("alice")
    assert client.get("/explore?page=99").status_code == 404
    assert client.get("/explore?page=1").status_code == 200


def test_login_works_without_referer_over_https(csrf_app):
    client = csrf_app.test_client()
    page = client.get("/auth/login", base_url="https://localhost")
    token = page.data.split(b'name="csrf_token" type="hidden" value="')[1].split(b'"')[0].decode()
    response = client.post(
        "/auth/login",
        data={"csrf_token": token, "username": "nobody", "password": "x"},
        base_url="https://localhost",
    )
    # 302 back to the login form = CSRF passed and the password was checked; strict mode gave 400.
    assert response.status_code == 302
