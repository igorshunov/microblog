from flask import request, url_for
from sqlalchemy import select

from app.api import bp
from app.api.auth import token_auth
from app.api.errors import bad_request, error_response
from app.api.serializers import collection_to_dict, post_to_dict
from app.extensions import db
from app.models import Post, User

MAX_BODY_LENGTH = 280


@bp.route("/posts", methods=["GET"])
@token_auth.login_required
def get_posts():
    query = select(Post).order_by(Post.timestamp.desc(), Post.id.desc())
    return collection_to_dict(query, "api.get_posts", post_to_dict)


@bp.route("/posts/<int:id>", methods=["GET"])
@token_auth.login_required
def get_post(id):
    return post_to_dict(db.get_or_404(Post, id))


@bp.route("/users/<int:id>/posts", methods=["GET"])
@token_auth.login_required
def get_user_posts(id):
    user = db.get_or_404(User, id)
    query = user.posts.select().order_by(Post.timestamp.desc(), Post.id.desc())
    return collection_to_dict(query, "api.get_user_posts", post_to_dict, id=id)


@bp.route("/feed", methods=["GET"])
@token_auth.login_required
def get_feed():
    query = token_auth.current_user().followed_posts()
    return collection_to_dict(query, "api.get_feed", post_to_dict)


@bp.route("/posts", methods=["POST"])
@token_auth.login_required
def create_post():
    data = request.get_json(silent=True)
    body = data.get("body") if isinstance(data, dict) else None
    if not isinstance(body, str) or not 0 < len(body.strip()) <= MAX_BODY_LENGTH:
        return bad_request(f"body must be a string of 1 to {MAX_BODY_LENGTH} characters")
    post = Post(body=body.strip(), author=token_auth.current_user())
    db.session.add(post)
    db.session.commit()
    return post_to_dict(post), 201, {"Location": url_for("api.get_post", id=post.id)}


@bp.route("/posts/<int:id>", methods=["DELETE"])
@token_auth.login_required
def delete_post(id):
    post = db.get_or_404(Post, id)
    if post.user_id != token_auth.current_user().id:
        return error_response(403, "you can only delete your own posts")
    db.session.delete(post)
    db.session.commit()
    return "", 204
