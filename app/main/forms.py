from flask import request
from flask_babel import _
from flask_babel import lazy_gettext as _l
from flask_wtf import FlaskForm
from sqlalchemy import select
from wtforms import StringField, SubmitField, TextAreaField
from wtforms.validators import DataRequired, Length, ValidationError

from app.extensions import db
from app.models import User
from app.utils import is_protected


class PostForm(FlaskForm):
    body = TextAreaField(_l("Say something"), validators=[DataRequired(), Length(min=1, max=280)])
    submit = SubmitField(_l("Submit"))


class EditProfileForm(FlaskForm):
    username = StringField(_l("Username"), validators=[DataRequired(), Length(max=64)])
    about_me = TextAreaField(_l("About me"), validators=[Length(max=140)])
    submit = SubmitField(_l("Submit"))

    def __init__(self, original_username, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.original_username = original_username

    def validate_username(self, username):
        if username.data == self.original_username:
            return
        if is_protected(self.original_username):
            raise ValidationError(_("The demo account's username cannot be changed."))
        query = select(User).where(User.username == username.data)
        if db.session.scalar(query) is not None:
            raise ValidationError(_("Please use a different username."))


class EmptyForm(FlaskForm):
    """A form with only a CSRF token and a button (follow / unfollow)."""

    submit = SubmitField("Submit")


class MessageForm(FlaskForm):
    message = TextAreaField(_l("Message"), validators=[DataRequired(), Length(min=1, max=280)])
    submit = SubmitField(_l("Submit"))


class SearchForm(FlaskForm):
    """GET form: reads ?q= from the query string, no CSRF token."""

    q = StringField(_l("Search"), validators=[DataRequired(), Length(max=100)])

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("formdata", request.args)
        kwargs.setdefault("meta", {"csrf": False})
        super().__init__(*args, **kwargs)
