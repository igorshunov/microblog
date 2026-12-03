"""REST endpoints used by AI agents: current user, lookup by name, follow, search, messages."""

import pytest

from app.extensions import db
from app.models import Message


@pytest.fixture
def headers(alice, bearer):
    return bearer(alice)


def test_me_returns_the_token_owner_with_email(client, alice, headers):
    body = client.get("/api/me", headers=headers).json
    assert body["username"] == "alice" and body["email"] == alice.email
    assert body["_links"]["self"] == f"/api/users/{alice.id}"


def test_me_requires_a_token(client):
    assert client.get("/api/me").status_code == 401


def test_user_lookup_by_username(client, alice, bob, headers):
    body = client.get("/api/users/by-username/bob", headers=headers).json
    assert body["id"] == bob.id and "email" not in body
    assert body["is_following"] is False


def test_user_lookup_by_username_for_self_has_email_and_no_follow_flag(client, alice, headers):
    body = client.get("/api/users/by-username/alice", headers=headers).json
    assert body["email"] == alice.email and "is_following" not in body


def test_user_lookup_unknown_name_is_404(client, alice, headers):
    response = client.get("/api/users/by-username/ghost", headers=headers)
    assert response.status_code == 404 and response.json == {"error": "Not Found"}


def test_user_lookup_needs_a_token(client, alice):
    assert client.get("/api/users/by-username/alice").status_code == 401


def test_follow_and_unfollow_are_idempotent(client, alice, bob, headers):
    url = f"/api/users/{bob.id}/follow"
    first = client.post(url, headers=headers)
    assert first.status_code == 200 and first.json["is_following"] is True
    assert client.post(url, headers=headers).status_code == 200
    assert alice.is_following(bob) and bob.followers_count() == 1
    gone = client.delete(url, headers=headers)
    assert gone.status_code == 200 and gone.json["is_following"] is False
    assert client.delete(url, headers=headers).status_code == 200
    assert not alice.is_following(bob)


def test_cannot_follow_yourself_or_unknown_users(client, alice, headers):
    response = client.post(f"/api/users/{alice.id}/follow", headers=headers)
    assert response.status_code == 400 and "yourself" in response.json["message"]
    assert client.post("/api/users/999/follow", headers=headers).status_code == 404


def test_follow_needs_a_token(client, alice, bob):
    assert client.post(f"/api/users/{bob.id}/follow").status_code == 401
    assert client.delete(f"/api/users/{bob.id}/follow").status_code == 401


def test_search_finds_posts_and_keeps_the_query_in_links(client, alice, bob, make_post, headers):
    for number in range(3):
        make_post(bob, f"Flask is great {number}")
    make_post(bob, "nothing relevant")
    body = client.get("/api/search/posts?q=flask&per_page=2", headers=headers).json
    assert body["_meta"]["total_items"] == 3 and len(body["items"]) == 2
    assert body["items"][0]["author"] == "bob"
    assert "q=flask" in body["_links"]["next"]


def test_search_treats_wildcards_literally(client, alice, make_post, headers):
    make_post(alice, "100% done")
    make_post(alice, "plain text")
    items = client.get("/api/search/posts?q=%25", headers=headers).json["items"]
    assert [item["body"] for item in items] == ["100% done"]


@pytest.mark.parametrize("query", ["", "   ", "x" * 101])
def test_search_rejects_empty_or_long_queries(client, alice, headers, query):
    response = client.get("/api/search/posts", query_string={"q": query}, headers=headers)
    assert response.status_code == 400 and "q must be" in response.json["message"]


def test_search_needs_a_token(client):
    assert client.get("/api/search/posts?q=a").status_code == 401


def test_send_message_and_read_the_inbox(client, alice, bob, bearer, headers):
    response = client.post(
        f"/api/users/{bob.id}/messages", json={"body": "  привет, Боб  "}, headers=headers
    )
    assert response.status_code == 201
    assert response.json["body"] == "привет, Боб"
    assert (response.json["sender"], response.json["recipient"]) == ("alice", "bob")
    inbox = client.get("/api/messages", headers=bearer(bob)).json
    assert [m["body"] for m in inbox["items"]] == ["привет, Боб"]
    assert client.get("/api/messages", headers=headers).json["items"] == []


def test_reading_the_inbox_keeps_messages_unread(client, alice, bob, bearer):
    alice.send_message(bob, "hi")
    db.session.commit()
    client.get("/api/messages", headers=bearer(bob))
    assert bob.unread_message_count() == 1


def test_inbox_is_newest_first_and_paginated(client, alice, bob, bearer):
    for number in range(3):
        alice.send_message(bob, f"m{number}")
    db.session.commit()
    body = client.get("/api/messages?per_page=2", headers=bearer(bob)).json
    assert [m["body"] for m in body["items"]] == ["m2", "m1"]
    assert body["_meta"]["total_items"] == 3 and body["_links"]["next"]


@pytest.mark.parametrize("payload", [{}, {"body": ""}, {"body": "x" * 281}, {"body": 5}, [1]])
def test_send_message_validates_the_body(client, alice, bob, headers, payload):
    response = client.post(f"/api/users/{bob.id}/messages", json=payload, headers=headers)
    assert response.status_code == 400 and "body must be" in response.json["message"]
    assert db.session.query(Message).count() == 0


def test_send_message_to_unknown_user_and_without_token(client, alice, bob, headers):
    assert (
        client.post("/api/users/999/messages", json={"body": "x"}, headers=headers).status_code
        == 404
    )
    assert client.post(f"/api/users/{bob.id}/messages", json={"body": "x"}).status_code == 401
    assert client.get("/api/messages").status_code == 401
