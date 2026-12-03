"""Microblog application package (application factory)."""

from flask import Flask

from config import config_for_env


def create_app(config_class=None):
    config_class = config_class or config_for_env()
    config_class.validate()
    app = Flask(__name__)
    app.config.from_object(config_class)

    from app.main import bp as main_bp

    app.register_blueprint(main_bp)
    return app
