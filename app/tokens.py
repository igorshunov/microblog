"""User behaviour built on tokens: password reset links and API access tokens."""

import secrets
from datetime import timedelta
from hashlib import sha256
from time import time

import jwt
from flask import current_app
from sqlalchemy import select

from app.extensions import db
from app.timeutil import as_utc, utcnow


def hash_token(token):
    return sha256(token.encode("utf-8")).hexdigest()


class ResetPasswordMixin:
    """Signed, expiring, single-use password reset tokens (JWT, HS256)."""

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

    @classmethod
    def verify_reset_password_token(cls, token):
        try:
            payload = jwt.decode(token, current_app.config["SECRET_KEY"], algorithms=["HS256"])
            user = db.session.get(cls, payload["reset_password"])
        except (jwt.InvalidTokenError, KeyError):
            return None
        if user is None or payload.get("fp") != user.reset_fingerprint():
            return None
        return user


class ApiTokenMixin:
    """Bearer tokens for the REST API; only a SHA-256 of the token is stored."""

    def get_token(self, expires_in=3600):
        """Issue a new API token (the previous one stops working)."""
        token = secrets.token_urlsafe(32)
        self.token_hash = hash_token(token)
        self.token_expiration = utcnow() + timedelta(seconds=expires_in)
        return token

    def has_active_token(self):
        return self.token_hash is not None and as_utc(self.token_expiration) > utcnow()

    def revoke_token(self):
        self.token_hash = None
        self.token_expiration = None

    @classmethod
    def check_token(cls, token):
        user = db.session.scalar(select(cls).where(cls.token_hash == hash_token(token)))
        if user is None or as_utc(user.token_expiration) <= utcnow():
            return None
        return user
