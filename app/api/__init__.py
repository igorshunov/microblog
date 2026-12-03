"""REST API: HTTP Basic to obtain a token, Bearer token for everything else."""

from flask import Blueprint

bp = Blueprint("api", __name__)

from app.api import errors, messages, posts, search, tokens, users  # noqa: E402, F401
