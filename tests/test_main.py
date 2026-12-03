import pytest
from sqlalchemy import select

from app.extensions import db
from app.models import Post, User


@pytest.fixture
def logged_in(client, alice, login):
    login("alice")
    return client


def page(client, url, **kwargs):
    response = client.get(url, **kwargs)
    assert response.status_code == 200
    return response.get_data(as_text=True)


def test_create_post(logged_in, alice):
    response = logged_in.post("/", data={"body": "my first post"}, follow_redirects=True)
    assert "Your post is now live!" in response.get_data(as_text=True)
    assert db.session.scalar(select(Post)).body == "my first post"
    assert db.session.scalar(select(Post)).author == alice


@pytest.mark.parametrize("body", ["", "x" * 281])
def test_invalid_post_is_not_saved(logged_in, body):
    logged_in.post("/", data={"body": body})
    assert db.session.scalar(select(Post)) is None


def test_post_text_is_escaped(logged_in):
    logged_in.post("/", data={"body": "<script>alert(1)</script>"})
    html = page(logged_in, "/user/alice")
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html


def test_home_feed_has_own_and_followed_posts_only(logged_in, alice, bob, make_user, make_post):
    stranger = make_user("stranger")
    make_post(alice, "own post")
    make_post(bob, "followed post")
    make_post(stranger, "stranger post")
    alice.follow(bob)
    db.session.commit()

    html = page(logged_in, "/")
    assert "own post" in html and "followed post" in html
    assert "stranger post" not in html


def test_explore_shows_everyone(logged_in, bob, make_post):
    make_post(bob, "post by bob")
    assert "post by bob" in page(logged_in, "/explore")


def test_profile_page(logged_in, bob, make_post):
    bob.about_me = "I like tests"
    make_post(bob, "bob wrote this")
    db.session.commit()
    html = page(logged_in, "/user/bob")
    assert "I like tests" in html and "bob wrote this" in html
    assert "gravatar.com/avatar/" in html


def test_unknown_profile_is_404(logged_in):
    assert logged_in.get("/user/ghost").status_code == 404


def test_edit_profile(logged_in, alice):
    response = logged_in.post(
        "/edit_profile", data={"username": "alice2", "about_me": "new bio"}, follow_redirects=True
    )
    assert "Your changes have been saved." in response.get_data(as_text=True)
    assert alice.username == "alice2" and alice.about_me == "new bio"


def test_edit_profile_rejects_taken_username(logged_in, alice, bob):
    response = logged_in.post("/edit_profile", data={"username": "bob", "about_me": ""})
    assert "Please use a different username." in response.get_data(as_text=True)
    assert alice.username == "alice"


def test_last_seen_is_updated_on_request(logged_in, alice):
    alice.last_seen = None
    db.session.commit()
    page(logged_in, "/")
    assert alice.last_seen is not None


def test_follow_and_unfollow_through_the_site(logged_in, alice, bob):
    logged_in.post("/follow/bob")
    assert alice.is_following(bob)
    assert "1 follower" in page(logged_in, "/user/bob")
    logged_in.post("/unfollow/bob")
    assert not alice.is_following(bob)


def test_cannot_follow_yourself_or_unknown_users(logged_in, alice):
    response = logged_in.post("/follow/alice", follow_redirects=True)
    assert "You cannot follow or unfollow yourself!" in response.get_data(as_text=True)
    assert alice.following_count() == 0
    response = logged_in.post("/follow/ghost", follow_redirects=True)
    assert "User ghost not found." in response.get_data(as_text=True)


def test_follow_requires_post(logged_in):
    assert logged_in.get("/follow/bob").status_code == 405


def test_pagination(logged_in, alice, make_post):
    for number in range(1, 8):
        make_post(alice, f"numbered post {number}")  # 3 posts per page in tests
    first = page(logged_in, "/explore")
    assert "numbered post 7" in first and "numbered post 4" not in first
    assert "page=2" in first and "1 / 3" in first
    last = page(logged_in, "/explore?page=3")
    assert "numbered post 1" in last and "3 / 3" in last
    assert logged_in.get("/explore?page=99").status_code == 404
    assert page(logged_in, "/explore?page=abc")


def test_search_finds_posts_case_insensitively(logged_in, bob, make_post):
    make_post(bob, "Learning Flask today")
    make_post(bob, "Изучаю Питон")
    make_post(bob, "Something else")
    html = page(logged_in, "/search?q=flask")
    assert "Learning Flask today" in html and "Something else" not in html
    assert "Изучаю Питон" in page(logged_in, "/search?q=питон")


def test_search_treats_wildcards_literally(logged_in, bob, make_post):
    make_post(bob, "plain text")
    make_post(bob, "100% done")
    html = page(logged_in, "/search?q=%25")
    assert "100% done" in html and "plain text" not in html


def test_search_results_are_paginated_and_keep_the_query(logged_in, bob, make_post):
    for number in range(5):
        make_post(bob, f"needle {number}")
    assert "q=needle" in page(logged_in, "/search?q=needle")


def test_empty_search_redirects_to_explore(logged_in):
    response = logged_in.get("/search?q=")
    assert response.status_code == 302 and response.headers["Location"].endswith("/explore")


def test_search_requires_login(client):
    assert client.get("/search?q=x").status_code == 302


def test_private_message_and_unread_counter(client, alice, bob, login):
    login("alice")
    response = client.post("/send_message/bob", data={"message": "hi bob"}, follow_redirects=True)
    assert "Your message has been sent." in response.get_data(as_text=True)
    client.post("/auth/logout")

    login("bob")
    assert 'id="message_count"' in page(client, "/")
    assert client.get("/notifications").json[0]["data"] == 1
    assert "hi bob" in page(client, "/messages")
    assert client.get("/notifications").json[0]["data"] == 0
    assert bob.unread_message_count() == 0


def test_message_to_unknown_user_is_404(logged_in):
    assert logged_in.get("/send_message/ghost").status_code == 404


def test_interface_language_can_be_switched(client):
    client.get("/language/ru")
    assert "Вход" in page(client, "/auth/login")
    client.get("/language/en")
    assert "Sign In" in page(client, "/auth/login")


def test_interface_is_russian_by_default(app):
    app.config["BABEL_DEFAULT_LOCALE"] = "ru"
    html = page(app.test_client(), "/auth/login")
    assert 'lang="ru"' in html and "Вход" in html


def test_language_switch_ignores_foreign_redirects(client):
    response = client.get("/language/ru?next=//evil.example")
    assert response.headers["Location"] == "/index"
    assert client.get("/language/xx").status_code == 302


def test_html_404_page_and_json_404(client):
    response = client.get("/missing", headers={"Accept": "text/html"})
    assert response.status_code == 404 and "Page Not Found" in response.get_data(as_text=True)
    assert client.get("/missing", headers={"Accept": "application/json"}).json == {
        "error": "Not Found"
    }


def test_internal_error_page_and_rollback(app):
    @app.route("/boom")
    def boom():
        raise RuntimeError("boom")

    app.config["PROPAGATE_EXCEPTIONS"] = False
    response = app.test_client().get("/boom", headers={"Accept": "text/html"})
    assert response.status_code == 500
    assert "unexpected error" in response.get_data(as_text=True)
    assert db.session.scalar(select(User)) is None  # the session is still usable


def test_security_headers(client):
    headers = client.get("/auth/login").headers
    assert headers["X-Content-Type-Options"] == "nosniff"
    assert headers["X-Frame-Options"] == "DENY"


def test_health_check(client):
    response = client.get("/healthz")
    assert response.status_code == 200 and response.json == {"status": "ok"}
