"""Private messages and notifications."""

from flask import flash, jsonify, redirect, render_template, url_for
from flask_babel import _
from flask_login import current_user, login_required
from sqlalchemy import select

from app.extensions import db
from app.main import bp
from app.main.forms import MessageForm
from app.models import Message, Notification, User
from app.timeutil import utcnow
from app.utils import paginate


@bp.route("/send_message/<recipient>", methods=["GET", "POST"])
@login_required
def send_message(recipient):
    user = db.first_or_404(select(User).where(User.username == recipient))
    if user == current_user:
        flash(_("You cannot send a message to yourself."), "warning")
        return redirect(url_for("main.user", username=recipient))
    form = MessageForm()
    if form.validate_on_submit():
        current_user.send_message(user, form.message.data)
        db.session.commit()
        flash(_("Your message has been sent."), "success")
        return redirect(url_for("main.user", username=recipient))
    return render_template(
        "send_message.html", title=_("Send Message"), form=form, recipient=recipient
    )


@bp.route("/messages")
@login_required
def messages():
    current_user.last_message_read_time = utcnow()
    current_user.add_notification("unread_message_count", 0)
    db.session.commit()
    query = current_user.messages_received.select().order_by(Message.timestamp.desc())
    return render_template("messages.html", title=_("Messages"), messages=paginate(query))


@bp.route("/notifications")
@login_required
def notifications():
    query = current_user.notifications.select().order_by(Notification.timestamp.asc())
    return jsonify([n.to_dict() for n in db.session.scalars(query)])
