from flask import request

from app.api import bp
from app.api.auth import token_auth
from app.api.errors import bad_request
from app.api.serializers import collection_to_dict, post_to_dict
from app.search import search_posts_query

MAX_QUERY_LENGTH = 100


@bp.route("/search/posts", methods=["GET"])
@token_auth.login_required
def search_posts():
    """Posts matching ?q= (PostgreSQL full-text search, LIKE fallback), paginated."""
    text = request.args.get("q", "").strip()
    if not 0 < len(text) <= MAX_QUERY_LENGTH:
        return bad_request(f"q must be a string of 1 to {MAX_QUERY_LENGTH} characters")
    return collection_to_dict(search_posts_query(text), "api.search_posts", post_to_dict, q=text)
