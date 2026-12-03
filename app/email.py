"""E-mail sending (Flask-Mail). Without MAIL_SERVER the message is logged instead."""

from threading import Thread

from flask import current_app
from flask_mail import Message

from app.extensions import mail


def _send_async(app, msg):
    with app.app_context():
        try:
            mail.send(msg)
        except Exception:
            app.logger.exception("Failed to send e-mail %r", msg.subject)


def _log_instead_of_sending(app, msg):
    app.logger.info(
        "MAIL_SERVER is not set, e-mail is only logged.\nTo: %s\nSubject: %s\n\n%s",
        ", ".join(msg.recipients),
        msg.subject,
        msg.body,
    )


def send_email(subject, recipients, text_body, html_body, sender=None):
    app = current_app._get_current_object()
    msg = Message(subject, sender=sender, recipients=recipients)
    msg.body = text_body
    msg.html = html_body
    if not app.config.get("MAIL_SERVER"):
        _log_instead_of_sending(app, msg)
    elif app.config["MAIL_ASYNC"]:
        Thread(target=_send_async, args=(app, msg)).start()
    else:
        mail.send(msg)
    return msg
