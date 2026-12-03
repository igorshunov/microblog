"""Small helpers shared by blueprints."""

from urllib.parse import urlsplit


def is_safe_redirect_target(target):
    """Allow only local absolute paths, never other hosts (open redirect)."""
    if not target or not target.startswith("/") or target.startswith(("//", "/\\")):
        return False
    parts = urlsplit(target)
    return not parts.scheme and not parts.netloc
