"""Microblog application package (application factory)."""

from flask import Flask

from app.extensions import csrf, db, login, mail, migrate
from app.i18n import init_i18n
from app.log import configure_logging
from app.security import init_security
from config import config_for_env


def register_extensions(app):
    db.init_app(app)
    migrate.init_app(app, db)
    login.init_app(app)
    csrf.init_app(app)
    mail.init_app(app)
    init_i18n(app)


def register_blueprints(app):
    from app.api import bp as api_bp
    from app.auth import bp as auth_bp
    from app.errors import bp as errors_bp
    from app.main import bp as main_bp

    app.register_blueprint(errors_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp, url_prefix="/auth")
    app.register_blueprint(api_bp, url_prefix="/api")
    csrf.exempt(api_bp)  # the API authenticates with Basic / Bearer tokens, not cookies


def register_commands(app):
    from app.cli import seed_command

    app.cli.add_command(seed_command)


def create_app(config_class=None):
    config_class = config_class or config_for_env()
    config_class.validate()
    app = Flask(__name__)
    app.config.from_object(config_class)

    from app import models  # noqa: F401  (registers tables for migrations)

    register_extensions(app)
    register_blueprints(app)
    init_security(app)
    register_commands(app)
    configure_logging(app)
    return app
