"""Small helpers shared by blueprints."""

from urllib.parse import urlsplit

from flask import current_app, request

from app.extensions import db


def is_safe_redirect_target(target):
    """Allow only local absolute paths, never other hosts (open redirect)."""
    if not target or not target.startswith("/") or target.startswith(("//", "/\\")):
        return False
    parts = urlsplit(target)
    return not parts.scheme and not parts.netloc


def paginate(query):
    """Paginate a select() using ?page= and the POSTS_PER_PAGE setting."""
    page = request.args.get("page", 1, type=int)
    per_page = current_app.config["POSTS_PER_PAGE"]
    return db.paginate(query, page=page, per_page=per_page, error_out=False)
