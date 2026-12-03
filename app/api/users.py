from flask import request, url_for
from sqlalchemy import select

from app.api import bp
from app.api.auth import token_auth
from app.api.errors import bad_request, error_response
from app.api.serializers import collection_to_dict, user_to_dict
from app.api.validation import apply_user_data, validate_user_data
from app.extensions import db
from app.models import User


@bp.route("/users/<int:id>", methods=["GET"])
@token_auth.login_required
def get_user(id):
    user = db.get_or_404(User, id)
    own = token_auth.current_user() == user
    return user_to_dict(user, include_email=own)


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
    error = validate_user_data(data, user)
    if error:
        return bad_request(error)
    apply_user_data(user, data)
    db.session.commit()
    return user_to_dict(user, include_email=True)
