"""JSON representations of models and paginated collections."""

from flask import request, url_for
from sqlalchemy import func, select

from app.extensions import db
from app.models import Post
from app.timeutil import to_utc_iso

MAX_PER_PAGE = 100


def user_to_dict(user, include_email=False):
    data = {
        "id": user.id,
        "username": user.username,
        "last_seen": to_utc_iso(user.last_seen),
        "about_me": user.about_me,
        "post_count": db.session.scalar(select(func.count(Post.id)).where(Post.user_id == user.id)),
        "follower_count": user.followers_count(),
        "following_count": user.following_count(),
        "_links": {
            "self": url_for("api.get_user", id=user.id),
            "followers": url_for("api.get_followers", id=user.id),
            "following": url_for("api.get_following", id=user.id),
            "posts": url_for("api.get_user_posts", id=user.id),
            "avatar": user.avatar(128),
        },
    }
    if include_email:
        data["email"] = user.email
    return data


def post_to_dict(post):
    return {
        "id": post.id,
        "body": post.body,
        "timestamp": to_utc_iso(post.timestamp),
        "author": post.author.username,
        "_links": {
            "self": url_for("api.get_post", id=post.id),
            "author": url_for("api.get_user", id=post.user_id),
        },
    }


def page_args():
    page = max(request.args.get("page", 1, type=int), 1)
    per_page = min(max(request.args.get("per_page", 10, type=int), 1), MAX_PER_PAGE)
    return page, per_page


def collection_to_dict(query, endpoint, item_to_dict, **values):
    """Paginate `query` using ?page= and ?per_page= and describe it with links."""
    page, per_page = page_args()
    resources = db.paginate(query, page=page, per_page=per_page, error_out=False)

    def link(target_page):
        return url_for(endpoint, page=target_page, per_page=per_page, **values)

    return {
        "items": [item_to_dict(item) for item in resources.items],
        "_meta": {
            "page": page,
            "per_page": per_page,
            "total_pages": resources.pages,
            "total_items": resources.total,
        },
        "_links": {
            "self": link(page),
            "next": link(page + 1) if resources.has_next else None,
            "prev": link(page - 1) if resources.has_prev else None,
        },
    }
