"""Small helpers shared by blueprints."""

from urllib.parse import urlsplit

from flask import abort, current_app, request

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
    pagination = db.paginate(query, page=page, per_page=per_page, error_out=False)
    if page < 1 or (page > 1 and page > pagination.pages):
        abort(404)
    return pagination


def is_protected(username):
    """True for shared accounts (PROTECTED_USERS) whose login details must stay as published."""
    return username in current_app.config.get("PROTECTED_USERS", [])
