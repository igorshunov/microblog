from flask import request, url_for
from sqlalchemy import select

from app.api import bp
from app.api.auth import token_auth
from app.api.errors import bad_request, error_response
from app.api.serializers import collection_to_dict, user_to_dict
from app.api.validation import apply_user_data, validate_user_data
from app.extensions import db
from app.models import User
from app.utils import is_protected

LOGIN_FIELDS = {"username", "email", "password"}


def profile_payload(user):
    """A user as seen by the token owner: own e-mail, or whether the owner follows them."""
    viewer = token_auth.current_user()
    data = user_to_dict(user, include_email=viewer == user)
    if viewer != user:
        data["is_following"] = viewer.is_following(user)
    return data


@bp.route("/me", methods=["GET"])
@token_auth.login_required
def get_me():
    return user_to_dict(token_auth.current_user(), include_email=True)


@bp.route("/users/<int:id>", methods=["GET"])
@token_auth.login_required
def get_user(id):
    return profile_payload(db.get_or_404(User, id))


@bp.route("/users/by-username/<path:username>", methods=["GET"])
@token_auth.login_required
def get_user_by_username(username):
    user = db.first_or_404(select(User).where(User.username == username))
    return profile_payload(user)


@bp.route("/users", methods=["GET"])
@token_auth.login_required
def get_users():
    return collection_to_dict(select(User).order_by(User.id), "api.get_users", user_to_dict)


@bp.route("/users/<int:id>/followers", methods=["GET"])
@token_auth.login_required
def get_followers(id):
    user = db.get_or_404(User, id)
    query = user.followers.select().order_by(User.id)
    return collection_to_dict(query, "api.get_followers", user_to_dict, id=id)


@bp.route("/users/<int:id>/following", methods=["GET"])
@token_auth.login_required
def get_following(id):
    user = db.get_or_404(User, id)
    query = user.following.select().order_by(User.id)
    return collection_to_dict(query, "api.get_following", user_to_dict, id=id)


@bp.route("/users", methods=["POST"])
def create_user():
    data = request.get_json(silent=True)
    error = validate_user_data(data)
    if error:
        return bad_request(error)
    user = User()
    apply_user_data(user, data)
    db.session.add(user)
    db.session.commit()
    return (
        user_to_dict(user, include_email=True),
        201,
        {"Location": url_for("api.get_user", id=user.id)},
    )


@bp.route("/users/<int:id>", methods=["PUT"])
@token_auth.login_required
def update_user(id):
    user = db.get_or_404(User, id)
    if token_auth.current_user() != user:
        return error_response(403, "you can only change your own account")
    data = request.get_json(silent=True)
    if is_protected(user.username) and isinstance(data, dict) and LOGIN_FIELDS & data.keys():
        return error_response(403, "the demo account's login details cannot be changed")
    error = validate_user_data(data, user)
    if error:
        return bad_request(error)
    apply_user_data(user, data)
    db.session.commit()
    return user_to_dict(user, include_email=True)


def change_follow(id, action):
    """Shared body of follow/unfollow: `action` is a User method name. Both are idempotent."""
    target = db.get_or_404(User, id)
    me = token_auth.current_user()
    if target == me:
        return bad_request("you cannot follow or unfollow yourself")
    getattr(me, action)(target)
    db.session.commit()
    return profile_payload(target)


@bp.route("/users/<int:id>/follow", methods=["POST"])
@token_auth.login_required
def follow_user(id):
    return change_follow(id, "follow")


@bp.route("/users/<int:id>/follow", methods=["DELETE"])
@token_auth.login_required
def unfollow_user(id):
    return change_follow(id, "unfollow")
