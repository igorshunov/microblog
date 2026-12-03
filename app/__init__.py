"""Microblog application package (application factory)."""

from flask import Flask

from app.extensions import db, migrate
from config import config_for_env


def create_app(config_class=None):
    config_class = config_class or config_for_env()
    config_class.validate()
    app = Flask(__name__)
    app.config.from_object(config_class)

    from app import models  # noqa: F401  (registers tables for migrations)

    db.init_app(app)
    migrate.init_app(app, db)

    from app.main import bp as main_bp

    app.register_blueprint(main_bp)
    return app
