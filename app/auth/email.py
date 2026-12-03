from flask import render_template
from flask_babel import _

from app.email import send_email


def send_password_reset_email(user):
    token = user.get_reset_password_token()
    send_email(
        _("[Microblog] Reset Your Password"),
        [user.email],
        render_template("email/reset_password.txt", user=user, token=token),
        render_template("email/reset_password.html", user=user, token=token),
    )
