"""Interface language: Russian by default, English on request (stored in the session)."""

from flask import current_app, session
from flask_babel import get_locale

from app.extensions import babel


def select_locale():
    language = session.get("lang")
    if language in current_app.config["LANGUAGES"]:
        return language
    return current_app.config["BABEL_DEFAULT_LOCALE"]


def init_i18n(app):
    babel.init_app(app, locale_selector=select_locale)
    app.jinja_env.globals["get_locale"] = get_locale
