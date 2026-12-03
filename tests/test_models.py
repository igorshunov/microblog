from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import Message, Notification, Post, User


def test_password_hashing(make_user):
    user = make_user("susan", password="cat-and-dog")
    assert user.password_hash != "cat-and-dog"
    assert not user.check_password("dog")
    assert user.check_password("cat-and-dog")


def test_avatar_uses_gravatar_md5_of_lowercased_email(make_user):
    user = make_user("john", email="John@Example.com")
    assert user.avatar(128) == (
        "https://www.gravatar.com/avatar/d4c74594d841139328695756648b6bd6?d=identicon&s=128"
    )


def test_follow_and_unfollow(alice, bob):
    assert alice.following_count() == 0
    alice.follow(bob)
    db.session.commit()
    assert alice.is_following(bob)
    assert not bob.is_following(alice)
    assert alice.following_count() == 1
    assert bob.followers_count() == 1

    alice.unfollow(bob)
    db.session.commit()
    assert not alice.is_following(bob)
    assert alice.following_count() == 0
    assert bob.followers_count() == 0


def test_follow_twice_does_not_duplicate(alice, bob):
    alice.follow(bob)
    alice.follow(bob)
    db.session.commit()
    assert bob.followers_count() == 1


def test_database_rejects_self_follow(alice):
    alice.following.add(alice)
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()


def test_followed_posts(make_user, make_post):
    now = datetime.now(UTC)
    john, susan, mary, david = (make_user(n) for n in ("john", "susan", "mary", "david"))
    p1 = make_post(john, "post from john", now + timedelta(seconds=1))
    p2 = make_post(susan, "post from susan", now + timedelta(seconds=4))
    p3 = make_post(mary, "post from mary", now + timedelta(seconds=3))
    p4 = make_post(david, "post from david", now + timedelta(seconds=2))

    john.follow(susan)
    john.follow(david)
    susan.follow(mary)
    mary.follow(david)
    db.session.commit()

    assert db.session.scalars(john.followed_posts()).all() == [p2, p4, p1]
    assert db.session.scalars(susan.followed_posts()).all() == [p2, p3]
    assert db.session.scalars(mary.followed_posts()).all() == [p3, p4]
    assert db.session.scalars(david.followed_posts()).all() == [p4]


def test_username_and_email_are_unique(make_user):
    make_user("alice", email="a@example.com")
    for username, email in (("alice", "other@example.com"), ("other", "a@example.com")):
        db.session.add(User(username=username, email=email, password_hash="x"))
        with pytest.raises(IntegrityError):
            db.session.commit()
        db.session.rollback()


def test_post_requires_existing_author(app):
    db.session.add(Post(body="orphan", user_id=999))
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()


def test_deleting_a_user_cascades_in_the_database(alice, bob, make_post):
    make_post(alice, "bye")
    bob.send_message(alice, "hi")
    db.session.commit()

    db.session.execute(delete(User).where(User.id == alice.id))
    db.session.commit()

    assert db.session.scalars(select(Post)).all() == []
    assert db.session.scalars(select(Message)).all() == []


def test_messages_and_unread_count(alice, bob):
    assert bob.unread_message_count() == 0
    alice.send_message(bob, "first")
    alice.send_message(bob, "second")
    db.session.commit()

    assert bob.unread_message_count() == 2
    assert alice.unread_message_count() == 0
    received = db.session.scalars(bob.messages_received.select()).all()
    assert {m.body for m in received} == {"first", "second"}
    assert all(m.author == alice for m in received)


def test_reading_messages_resets_unread_count(alice, bob):
    alice.send_message(bob, "hello")
    db.session.commit()
    bob.last_message_read_time = datetime.now(UTC) + timedelta(seconds=1)
    db.session.commit()
    assert bob.unread_message_count() == 0


def test_notification_is_replaced_not_duplicated(alice):
    alice.add_notification("unread_message_count", 1)
    alice.add_notification("unread_message_count", 5)
    db.session.commit()
    notifications = db.session.scalars(select(Notification)).all()
    assert [n.payload for n in notifications] == [5]


def test_reset_password_token_roundtrip(alice):
    token = alice.get_reset_password_token()
    assert User.verify_reset_password_token(token) == alice


def test_reset_password_token_is_rejected_when_garbage_expired_or_used(alice):
    assert User.verify_reset_password_token("not-a-token") is None
    assert User.verify_reset_password_token(alice.get_reset_password_token(expires_in=-1)) is None
    token = alice.get_reset_password_token()
    alice.set_password("brand-new-password")
    db.session.commit()
    assert User.verify_reset_password_token(token) is None


def test_api_token_lifecycle(alice):
    token = alice.get_token()
    db.session.commit()
    assert alice.token_hash != token  # only the hash is stored
    assert User.check_token(token) == alice
    assert User.check_token("wrong") is None

    alice.revoke_token()
    db.session.commit()
    assert User.check_token(token) is None


def test_expired_api_token_is_rejected(alice):
    token = alice.get_token(expires_in=-5)
    db.session.commit()
    assert User.check_token(token) is None
