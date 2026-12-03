from app.api import bp
from app.api.auth import basic_auth, token_auth
from app.extensions import db
from app.timeutil import to_utc_iso


@bp.route("/tokens", methods=["POST"])
@basic_auth.login_required
def get_token():
    user = basic_auth.current_user()
    token = user.get_token()
    db.session.commit()
    return {"token": token, "token_type": "Bearer", "expires_at": to_utc_iso(user.token_expiration)}


@bp.route("/tokens", methods=["DELETE"])
@token_auth.login_required
def revoke_token():
    token_auth.current_user().revoke_token()
    db.session.commit()
    return "", 204
