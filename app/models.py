"""Database models (PostgreSQL in production, SQLite in development and tests)."""

import secrets
from datetime import UTC, datetime, timedelta
from hashlib import md5, sha256
from time import time

import jwt
from flask import current_app
from flask_login import UserMixin
from sqlalchemy import (
    DDL,
    JSON,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Table,
    delete,
    event,
    func,
    or_,
    select,
)
from sqlalchemy.orm import Mapped, WriteOnlyMapped, mapped_column, relationship
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db, login

EPOCH = datetime(1970, 1, 1, tzinfo=UTC)


def utcnow():
    return datetime.now(UTC)


def as_utc(value):
    """SQLite returns naive datetimes; every stored time is UTC."""
    return value if value is None or value.tzinfo else value.replace(tzinfo=UTC)


def to_utc_iso(value):
    value = as_utc(value)
    return value.isoformat() if value else None


def hash_token(token):
    return sha256(token.encode("utf-8")).hexdigest()


# Self-referential many-to-many: follower_id follows followed_id.
followers_table = Table(
    "followers",
    db.metadata,
    Column("follower_id", Integer, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
    Column("followed_id", Integer, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
    CheckConstraint("follower_id <> followed_id", name="not_self_follow"),
    Index("ix_followers_followed_id", "followed_id"),
)


class User(UserMixin, db.Model):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint("length(username) > 0", name="username_not_empty"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(64), index=True, unique=True)
    email: Mapped[str] = mapped_column(String(120), index=True, unique=True)
    password_hash: Mapped[str] = mapped_column(String(256))
    about_me: Mapped[str | None] = mapped_column(String(140))
    last_seen: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=utcnow)
    last_message_read_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Only a SHA-256 of the API token is stored, never the token itself.
    token_hash: Mapped[str | None] = mapped_column(String(64), index=True, unique=True)
    token_expiration: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    posts: WriteOnlyMapped["Post"] = relationship(back_populates="author", passive_deletes=True)
    following: WriteOnlyMapped["User"] = relationship(
        secondary=followers_table,
        primaryjoin=(followers_table.c.follower_id == id),
        secondaryjoin=(followers_table.c.followed_id == id),
        back_populates="followers",
    )
    followers: WriteOnlyMapped["User"] = relationship(
        secondary=followers_table,
        primaryjoin=(followers_table.c.followed_id == id),
        secondaryjoin=(followers_table.c.follower_id == id),
        back_populates="following",
    )
    messages_sent: WriteOnlyMapped["Message"] = relationship(
        foreign_keys="Message.sender_id", back_populates="author", passive_deletes=True
    )
    messages_received: WriteOnlyMapped["Message"] = relationship(
        foreign_keys="Message.recipient_id", back_populates="recipient", passive_deletes=True
    )
    notifications: WriteOnlyMapped["Notification"] = relationship(
        back_populates="user", passive_deletes=True
    )

    def __repr__(self):
        return f"<User {self.username}>"

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def avatar(self, size):
        """Gravatar identicon URL derived from the e-mail address."""
        digest = md5(self.email.lower().encode("utf-8"), usedforsecurity=False).hexdigest()
        return f"https://www.gravatar.com/avatar/{digest}?d=identicon&s={size}"

    def reset_fingerprint(self):
        """Changes whenever the password changes, so used reset tokens die."""
        return sha256(self.password_hash.encode("utf-8")).hexdigest()[:16]

    def get_reset_password_token(self, expires_in=600):
        payload = {
            "reset_password": self.id,
            "fp": self.reset_fingerprint(),
            "exp": time() + expires_in,
        }
        return jwt.encode(payload, current_app.config["SECRET_KEY"], algorithm="HS256")

    @staticmethod
    def verify_reset_password_token(token):
        try:
            payload = jwt.decode(token, current_app.config["SECRET_KEY"], algorithms=["HS256"])
            user = db.session.get(User, payload["reset_password"])
        except (jwt.InvalidTokenError, KeyError):
            return None
        if user is None or payload.get("fp") != user.reset_fingerprint():
            return None
        return user

    def get_token(self, expires_in=3600):
        """Issue a new API token (the previous one stops working)."""
        token = secrets.token_urlsafe(32)
        self.token_hash = hash_token(token)
        self.token_expiration = utcnow() + timedelta(seconds=expires_in)
        return token

    def revoke_token(self):
        self.token_hash = None
        self.token_expiration = None

    @staticmethod
    def check_token(token):
        user = db.session.scalar(select(User).where(User.token_hash == hash_token(token)))
        if user is None or as_utc(user.token_expiration) <= utcnow():
            return None
        return user

    def follow(self, user):
        if not self.is_following(user):
            self.following.add(user)

    def unfollow(self, user):
        if self.is_following(user):
            self.following.remove(user)

    def is_following(self, user):
        query = self.following.select().where(User.id == user.id)
        return db.session.scalar(query) is not None

    def followers_count(self):
        query = select(func.count()).select_from(self.followers.select().subquery())
        return db.session.scalar(query)

    def following_count(self):
        query = select(func.count()).select_from(self.following.select().subquery())
        return db.session.scalar(query)

    def followed_posts(self):
        """Posts of the users I follow plus my own, newest first."""
        followed_ids = select(followers_table.c.followed_id).where(
            followers_table.c.follower_id == self.id
        )
        return (
            select(Post)
            .where(or_(Post.user_id.in_(followed_ids), Post.user_id == self.id))
            .order_by(Post.timestamp.desc())
        )

    def unread_message_count(self):
        last_read = self.last_message_read_time or EPOCH
        query = (
            select(func.count())
            .select_from(Message)
            .where(Message.recipient_id == self.id, Message.timestamp > last_read)
        )
        return db.session.scalar(query)

    def add_notification(self, name, data):
        """Keep a single, latest notification per name (replaces the old one)."""
        db.session.execute(
            delete(Notification).where(Notification.user_id == self.id, Notification.name == name)
        )
        notification = Notification(name=name, payload=data, user=self)
        db.session.add(notification)
        return notification

    def send_message(self, recipient, body):
        message = Message(author=self, recipient=recipient, body=body)
        db.session.add(message)
        recipient.add_notification("unread_message_count", recipient.unread_message_count())
        return message


class Post(db.Model):
    __tablename__ = "posts"
    __table_args__ = (CheckConstraint("length(body) > 0", name="body_not_empty"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    body: Mapped[str] = mapped_column(String(280))
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, default=utcnow)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)

    author: Mapped[User] = relationship(back_populates="posts")

    def __repr__(self):
        return f"<Post {self.id}>"


# Full-text index used by app.search on PostgreSQL (SQLite has no to_tsvector).
FTS_INDEX_SQL = (
    "CREATE INDEX IF NOT EXISTS ix_posts_body_fts ON posts USING gin (to_tsvector('russian', body))"
)
event.listen(Post.__table__, "after_create", DDL(FTS_INDEX_SQL).execute_if(dialect="postgresql"))


class Message(db.Model):
    __tablename__ = "messages"
    __table_args__ = (CheckConstraint("length(body) > 0", name="body_not_empty"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    sender_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    recipient_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    body: Mapped[str] = mapped_column(String(280))
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, default=utcnow)

    author: Mapped[User] = relationship(foreign_keys=[sender_id], back_populates="messages_sent")
    recipient: Mapped[User] = relationship(
        foreign_keys=[recipient_id], back_populates="messages_received"
    )


class Notification(db.Model):
    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(128), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, default=utcnow)
    payload: Mapped[dict | int | None] = mapped_column(JSON)

    user: Mapped[User] = relationship(back_populates="notifications")

    def to_dict(self):
        return {"name": self.name, "data": self.payload, "timestamp": to_utc_iso(self.timestamp)}


@login.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))
