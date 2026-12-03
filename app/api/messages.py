"""Private messages over the API: read the inbox, send a message to a user."""

from flask import request, url_for

from app.api import bp
from app.api.auth import token_auth
from app.api.errors import bad_request
from app.api.serializers import collection_to_dict
from app.api.validation import body_error, clean_body
from app.extensions import db
from app.models import Message, User
from app.timeutil import to_utc_iso

MAX_MESSAGE_LENGTH = 280


def message_to_dict(message):
    return {
        "id": message.id,
        "body": message.body,
        "timestamp": to_utc_iso(message.timestamp),
        "sender": message.author.username,
        "recipient": message.recipient.username,
        "_links": {
            "sender": url_for("api.get_user", id=message.sender_id),
            "recipient": url_for("api.get_user", id=message.recipient_id),
        },
    }


@bp.route("/messages", methods=["GET"])
@token_auth.login_required
def get_messages():
    """The token owner's inbox, newest first. Reading it does not mark messages as read."""
    inbox = token_auth.current_user().messages_received.select()
    query = inbox.order_by(Message.timestamp.desc(), Message.id.desc())
    return collection_to_dict(query, "api.get_messages", message_to_dict)


@bp.route("/users/<int:id>/messages", methods=["POST"])
@token_auth.login_required
def send_message(id):
    recipient = db.get_or_404(User, id)
    if recipient == token_auth.current_user():
        return bad_request("you cannot send a message to yourself")
    body = clean_body(request.get_json(silent=True), MAX_MESSAGE_LENGTH)
    if body is None:
        return bad_request(body_error(MAX_MESSAGE_LENGTH))
    message = token_auth.current_user().send_message(recipient, body)
    db.session.commit()
    return message_to_dict(message), 201
