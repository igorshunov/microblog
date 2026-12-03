"""Logging setup."""

import logging


def configure_logging(app):
    """Make application messages (including console e-mail) visible at INFO."""
    app.logger.setLevel(logging.INFO)
