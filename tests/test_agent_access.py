"""Profile page section "AI agent access (MCP)": create, show once, revoke an API token."""

import re
from datetime import timedelta

import pytest

from app.extensions import db
from app.models import User
from app.timeutil import as_utc, utcnow
from tests.conftest import PASSWORD
from tests.mcp_support import mcp_client


@pytest.fixture
def logged_in(client, alice, login):
    login("alice")
    return client


def create_token(client):
    response = client.post("/agent_token")
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    return re.search(r'id="new-token"[^>]*value="([^"]+)"', html).group(1), html


def api_status(client, token, path="/api/me"):
    return client.get(path, headers={"Authorization": f"Bearer {token}"}).status_code


def test_section_is_on_the_edit_profile_page(logged_in):
    html = logged_in.get("/edit_profile").get_data(as_text=True)
    assert "AI agent access (MCP)" in html and 'id="agent-access"' in html
    assert "You have no active access token." in html
    assert "claude mcp add --transport http microblog http://localhost/mcp" in html
    assert "Bearer &lt;TOKEN&gt;" in html and "&#34;mcpServers&#34;" in html
    assert "Revoke token" not in html


def test_profile_page_links_to_the_section(logged_in):
    html = logged_in.get("/user/alice").get_data(as_text=True)
    assert "/edit_profile#agent-access" in html


def test_creating_a_token_shows_it_once_with_ready_commands(logged_in, alice):
    token, html = create_token(logged_in)
    assert len(token) >= 32
    assert f'--header "Authorization: Bearer {token}"' in html.replace("&#34;", '"')
    assert f"Bearer {token}" in html and "Your new token. Copy it now" in html
    assert "Revoke token" in html and "Create a new token" in html
    again = logged_in.get("/edit_profile").get_data(as_text=True)
    assert token not in again and "An access token is active until" in again


def test_new_token_page_is_not_cached(logged_in):
    response = logged_in.post("/agent_token")
    assert response.headers["Cache-Control"] == "no-store"


def test_only_a_hash_of_the_token_is_stored(logged_in, alice):
    token, _html = create_token(logged_in)
    assert alice.token_hash and token not in alice.token_hash
    assert alice.has_active_token()


def test_token_works_for_the_rest_api_and_lasts_thirty_days(logged_in, alice, app):
    token, _html = create_token(logged_in)
    assert api_status(app.test_client(), token) == 200
    lifetime = as_utc(alice.token_expiration) - utcnow()
    assert timedelta(days=29, hours=23) < lifetime <= timedelta(days=30)


def test_lifetime_and_public_url_are_configurable(logged_in, alice, app):
    app.config.update(MCP_TOKEN_TTL_DAYS=7, MCP_PUBLIC_URL="https://blog.example.org/mcp")
    _token, html = create_token(logged_in)
    assert "https://blog.example.org/mcp" in html and "valid for 7 days" in html
    assert as_utc(alice.token_expiration) - utcnow() <= timedelta(days=7)


def test_creating_a_new_token_replaces_the_old_one(logged_in, app):
    first, _html = create_token(logged_in)
    second, _html = create_token(logged_in)
    other = app.test_client()
    assert first != second
    assert api_status(other, first) == 401 and api_status(other, second) == 200


def test_revoking_the_token(logged_in, alice, app):
    token, _html = create_token(logged_in)
    response = logged_in.post("/agent_token/revoke", follow_redirects=True)
    html = response.get_data(as_text=True)
    assert "The access token has been revoked." in html
    assert "You have no active access token." in html
    assert api_status(app.test_client(), token) == 401
    assert not alice.has_active_token()


def test_expired_token_is_shown_as_inactive(logged_in, alice):
    alice.get_token()
    alice.token_expiration = utcnow() - timedelta(seconds=1)
    db.session.commit()
    html = logged_in.get("/edit_profile").get_data(as_text=True)
    assert "You have no active access token." in html and "Revoke token" not in html


def test_other_users_are_not_affected(logged_in, bob, bearer, app):
    bobs_headers = bearer(bob)
    create_token(logged_in)
    assert app.test_client().get("/api/me", headers=bobs_headers).json["username"] == "bob"


def test_routes_only_accept_post(logged_in):
    assert logged_in.get("/agent_token").status_code == 405
    assert logged_in.get("/agent_token/revoke").status_code == 405


@pytest.mark.parametrize("url", ["/agent_token", "/agent_token/revoke"])
def test_routes_need_login(client, url):
    response = client.post(url)
    assert response.status_code == 302 and "/auth/login" in response.headers["Location"]


def test_token_forms_are_protected_by_csrf(csrf_app):
    user = User(username="alice", email="alice@example.com")
    user.set_password(PASSWORD)
    db.session.add(user)
    db.session.commit()
    client = csrf_app.test_client()
    page = client.get("/auth/login").get_data(as_text=True)
    csrf = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', page).group(1)
    client.post("/auth/login", data={"username": "alice", "password": PASSWORD, "csrf_token": csrf})
    for url in ("/agent_token", "/agent_token/revoke"):
        assert client.post(url, headers={"Accept": "text/html"}).status_code == 400
    assert not user.has_active_token()
    edit = client.get("/edit_profile").get_data(as_text=True)
    page_csrf = re.search(r'action="/agent_token"[^>]*>\s*<input[^>]*value="([^"]+)"', edit).group(
        1
    )
    assert client.post("/agent_token", data={"csrf_token": page_csrf}).status_code == 200
    assert user.has_active_token()


def test_section_is_in_russian_by_default(client, alice, login):
    client.get("/language/ru")
    login("alice")
    html = client.get("/edit_profile").get_data(as_text=True)
    assert "Доступ для AI-агентов (MCP)" in html
    assert "Активного токена доступа нет." in html
    token, html = create_token(client)
    assert "Ваш новый токен. Скопируйте его сейчас" in html
    assert "действует 30 дней" in html


@pytest.mark.anyio
async def test_token_created_in_the_ui_works_through_the_mcp_server(logged_in, app):
    """The whole chain: UI creates a token -> MCP client sends it -> REST API -> Flask."""
    token, _html = create_token(logged_in)
    async with mcp_client(app, token) as agent:
        result = await agent.call_tool("create_post", {"text": "posted by an agent"})
        assert not result.is_error
        me = await agent.call_tool("whoami", {})
    assert me.structured_content["username"] == "alice" and me.structured_content["post_count"] == 1
