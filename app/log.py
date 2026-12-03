"""Logging: console, rotating log file and e-mail reports about errors."""

import logging
from logging.handlers import RotatingFileHandler, SMTPHandler
from pathlib import Path

LOG_FORMAT = "%(asctime)s %(levelname)s: %(message)s [in %(pathname)s:%(lineno)d]"


def add_file_handler(app):
    log_dir = Path(app.config["LOG_DIR"])
    try:
        log_dir.mkdir(parents=True, exist_ok=True)
    except OSError:
        app.logger.warning("Cannot create log directory %s, logging to console only", log_dir)
        return
    path = log_dir / "microblog.log"
    if any(getattr(h, "baseFilename", None) == str(path) for h in app.logger.handlers):
        return
    handler = RotatingFileHandler(
        path,
        maxBytes=app.config["LOG_MAX_BYTES"],
        backupCount=app.config["LOG_BACKUP_COUNT"],
        encoding="utf-8",
    )
    handler.setFormatter(logging.Formatter(LOG_FORMAT))
    app.logger.addHandler(handler)


def add_mail_handler(app):
    config = app.config
    if not (config["MAIL_SERVER"] and config["ADMINS"]) or app.debug:
        return
    auth = None
    if config["MAIL_USERNAME"] or config["MAIL_PASSWORD"]:
        auth = (config["MAIL_USERNAME"], config["MAIL_PASSWORD"])
    handler = SMTPHandler(
        mailhost=(config["MAIL_SERVER"], config["MAIL_PORT"]),
        fromaddr="no-reply@" + config["MAIL_SERVER"],
        toaddrs=config["ADMINS"],
        subject="Microblog failure",
        credentials=auth,
        secure=() if config["MAIL_USE_TLS"] else None,
    )
    handler.setLevel(logging.ERROR)
    app.logger.addHandler(handler)


def configure_logging(app):
    app.logger.setLevel(app.config["LOG_LEVEL"])
    if app.testing:
        return
    add_file_handler(app)
    add_mail_handler(app)
    app.logger.info("Microblog startup")
