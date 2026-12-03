import base64
from datetime import UTC, datetime, timedelta

import pytest

from app.extensions import db
from app.models import Post
from tests.conftest import PASSWORD


def basic(username, password=PASSWORD):
    raw = base64.b64encode(f"{username}:{password}".encode()).decode()
    return {"Authorization": f"Basic {raw}"}


@pytest.fixture
def auth(client):
    """Return Bearer headers for a user, obtained through POST /api/tokens."""

    def get_headers(username):
        response = client.post("/api/tokens", headers=basic(username))
        assert response.status_code == 200
        return {"Authorization": f"Bearer {response.json['token']}"}

    return get_headers


def test_token_endpoint_returns_a_bearer_token(client, alice):
    response = client.post("/api/tokens", headers=basic("alice"))
    assert response.status_code == 200
    assert response.json["token_type"] == "Bearer"
    assert len(response.json["token"]) >= 32 and response.json["expires_at"]


@pytest.mark.parametrize("headers", [{}, basic("alice", "wrong"), basic("ghost")])
def test_token_endpoint_rejects_bad_credentials(client, alice, headers):
    response = client.post("/api/tokens", headers=headers)
    assert response.status_code == 401
    assert response.json == {"error": "Unauthorized"}


def test_endpoints_require_a_valid_token(client, alice):
    for url in ("/api/users", "/api/users/1", "/api/posts", "/api/feed"):
        assert client.get(url).status_code == 401
    bad = {"Authorization": "Bearer nonsense"}
    assert client.get("/api/users", headers=bad).json == {"error": "Unauthorized"}


def test_revoked_token_stops_working(client, alice, auth):
    headers = auth("alice")
    assert client.get("/api/users", headers=headers).status_code == 200
    assert client.delete("/api/tokens", headers=headers).status_code == 204
    assert client.get("/api/users", headers=headers).status_code == 401


def test_expired_token_is_rejected(client, alice):
    token = alice.get_token()
    alice.token_expiration = datetime.now(UTC) - timedelta(seconds=1)
    db.session.commit()
    response = client.get("/api/users", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401


def test_create_user(client):
    payload = {"username": "ann", "email": "Ann@Example.com", "password": PASSWORD}
    response = client.post("/api/users", json=payload)
    assert response.status_code == 201
    assert response.headers["Location"] == f"/api/users/{response.json['id']}"
    assert response.json["email"] == "ann@example.com" and "password" not in response.json
    assert client.post("/api/tokens", headers=basic("ann")).status_code == 200


@pytest.mark.parametrize(
    ("payload", "message"),
    [
        ({"username": "x"}, "must include"),
        ({"username": "alice", "email": "n@example.com", "password": PASSWORD}, "username"),
        ({"username": "n", "email": "alice@example.com", "password": PASSWORD}, "email"),
        ({"username": "n", "email": "nonsense", "password": PASSWORD}, "valid email"),
        ({"username": "n", "email": "n@example.com", "password": "short"}, "password"),
        ({"username": "", "email": "n@example.com", "password": PASSWORD}, "username"),
        ({"username": 5, "email": "n@example.com", "password": PASSWORD}, "username"),
        (
            {
                "username": "n",
                "email": "n@example.com",
                "password": PASSWORD,
                "about_me": "x" * 141,
            },
            "about_me",
        ),
    ],
)
def test_create_user_validation(client, alice, payload, message):
    response = client.post("/api/users", json=payload)
    assert response.status_code == 400
    assert response.json["error"] == "Bad Request" and message in response.json["message"]


def test_create_user_rejects_non_json_bodies(client):
    for body in ("not json", "[1, 2]", ""):
        response = client.post("/api/users", data=body, content_type="application/json")
        assert response.status_code == 400


def test_user_list_is_paginated_with_links(client, alice, bob, make_user, auth):
    make_user("carol")
    headers = auth("alice")
    body = client.get("/api/users?per_page=2", headers=headers).json
    assert [u["username"] for u in body["items"]] == ["alice", "bob"]
    assert body["_meta"] == {"page": 1, "per_page": 2, "total_pages": 2, "total_items": 3}
    assert body["_links"]["prev"] is None
    second = client.get(body["_links"]["next"], headers=headers).json
    assert [u["username"] for u in second["items"]] == ["carol"]
    assert second["_links"]["next"] is None


def test_per_page_is_capped(client, alice, auth):
    meta = client.get("/api/users?per_page=100000", headers=auth("alice")).json["_meta"]
    assert meta["per_page"] == 100


def test_get_user_shows_email_only_to_its_owner(client, alice, bob, auth):
    headers = auth("alice")
    assert client.get(f"/api/users/{alice.id}", headers=headers).json["email"] == alice.email
    other = client.get(f"/api/users/{bob.id}", headers=headers).json
    assert "email" not in other and other["username"] == "bob"
    assert other["_links"]["self"] == f"/api/users/{bob.id}"


def test_unknown_user_gives_json_404(client, alice, auth):
    response = client.get("/api/users/999", headers=auth("alice"))
    assert response.status_code == 404 and response.json["error"] == "Not Found"
    assert client.get("/api/nothing-here").json == {"error": "Not Found"}


def test_update_own_user(client, alice, auth):
    response = client.put(
        f"/api/users/{alice.id}",
        json={"about_me": "hello", "username": "alice2"},
        headers=auth("alice"),
    )
    assert response.status_code == 200
    assert (alice.about_me, alice.username) == ("hello", "alice2")


def test_cannot_update_someone_else_or_take_a_used_username(client, alice, bob, auth):
    headers = auth("alice")
    forbidden = client.put(f"/api/users/{bob.id}", json={"about_me": "hacked"}, headers=headers)
    assert forbidden.status_code == 403 and bob.about_me is None
    taken = client.put(f"/api/users/{alice.id}", json={"username": "bob"}, headers=headers)
    assert taken.status_code == 400


def test_followers_and_following(client, alice, bob, auth):
    alice.follow(bob)
    db.session.commit()
    headers = auth("alice")
    following = client.get(f"/api/users/{alice.id}/following", headers=headers).json
    followers = client.get(f"/api/users/{bob.id}/followers", headers=headers).json
    assert [u["username"] for u in following["items"]] == ["bob"]
    assert [u["username"] for u in followers["items"]] == ["alice"]
    assert client.get(f"/api/users/{alice.id}/followers", headers=headers).json["items"] == []


def test_create_and_read_posts(client, alice, auth):
    headers = auth("alice")
    created = client.post("/api/posts", json={"body": "  api post  "}, headers=headers)
    assert created.status_code == 201 and created.json["body"] == "api post"
    assert created.headers["Location"] == f"/api/posts/{created.json['id']}"
    assert client.get(created.headers["Location"], headers=headers).json["author"] == "alice"
    listing = client.get("/api/posts", headers=headers).json
    assert listing["_meta"]["total_items"] == 1
    assert (
        client.get(f"/api/users/{alice.id}/posts", headers=headers).json["items"][0]["id"]
        == created.json["id"]
    )


@pytest.mark.parametrize(
    "payload", [{}, {"body": ""}, {"body": "   "}, {"body": "x" * 281}, {"body": 7}]
)
def test_create_post_validation(client, alice, auth, payload):
    response = client.post("/api/posts", json=payload, headers=auth("alice"))
    assert response.status_code == 400
    assert db.session.get(Post, 1) is None


def test_feed_contains_followed_users_posts(client, alice, bob, make_post, auth):
    make_post(bob, "from bob")
    alice.follow(bob)
    db.session.commit()
    feed = client.get("/api/feed", headers=auth("alice")).json
    assert [p["body"] for p in feed["items"]] == ["from bob"]


def test_delete_post_only_by_its_author(client, alice, bob, make_post, auth):
    post = make_post(alice, "mine")
    assert client.delete(f"/api/posts/{post.id}", headers=auth("bob")).status_code == 403
    assert client.delete(f"/api/posts/{post.id}", headers=auth("alice")).status_code == 204
    assert db.session.get(Post, post.id) is None


def test_api_does_not_use_csrf_tokens(csrf_app):
    client = csrf_app.test_client()
    payload = {"username": "ann", "email": "ann@example.com", "password": PASSWORD}
    assert client.post("/api/users", json=payload).status_code == 201


def test_every_http_error_under_api_is_json(client, alice, auth):
    headers = auth("alice")
    response = client.delete("/api/users", headers=headers)  # no such method on this route
    assert response.status_code == 405 and response.json == {"error": "Method Not Allowed"}
    assert client.put("/api/users/abc", headers=headers).json == {"error": "Not Found"}
