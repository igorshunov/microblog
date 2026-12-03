import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
from types import SimpleNamespace

import pytest
from flask import url_for

from app import create_app
from app.email import _send_async, send_email
from app.extensions import mail
from tests.conftest import EnglishTestConfig


def send_sample(app):
    with app.test_request_context():
        return send_email("Subject line", ["to@example.com"], "plain body", "<p>html</p>")


def test_email_is_only_logged_when_mail_server_is_not_set(app, caplog):
    app.config["MAIL_SERVER"] = None
    with caplog.at_level(logging.INFO), mail.record_messages() as outbox:
        send_sample(app)
    assert outbox == []
    assert "Subject line" in caplog.text and "plain body" in caplog.text


def test_email_is_sent_through_flask_mail_when_configured(app):
    with mail.record_messages() as outbox:
        send_sample(app)
    assert [m.subject for m in outbox] == ["Subject line"]
    assert outbox[0].html == "<p>html</p>"


def test_email_can_be_sent_in_a_background_thread(app, monkeypatch):
    started = []

    class ImmediateThread:
        def __init__(self, target, args):
            self.target, self.args = target, args

        def start(self):
            started.append(self)
            self.target(*self.args)

    monkeypatch.setattr("app.email.Thread", ImmediateThread)
    app.config["MAIL_ASYNC"] = True
    with mail.record_messages() as outbox:
        send_sample(app)
    assert len(started) == 1 and len(outbox) == 1


def test_background_send_failure_is_logged_not_raised(app, monkeypatch, caplog):
    def broken_send(_message):
        raise OSError("smtp down")

    monkeypatch.setattr(mail, "send", broken_send)
    with caplog.at_level(logging.ERROR):
        _send_async(app, SimpleNamespace(subject="s"))
    assert "Failed to send e-mail" in caplog.text


@pytest.fixture
def file_logging_app(tmp_path):
    class FileLogConfig(EnglishTestConfig):
        TESTING = False
        LOG_DIR = str(tmp_path / "logs")
        LOG_MAX_BYTES = 2000
        LOG_BACKUP_COUNT = 3

    app = create_app(FileLogConfig)
    yield app
    for handler in list(app.logger.handlers):
        if isinstance(handler, RotatingFileHandler):
            app.logger.removeHandler(handler)
            handler.close()


def test_log_file_is_rotated(file_logging_app, tmp_path):
    handlers = file_logging_app.logger.handlers
    handler = next(h for h in handlers if isinstance(h, RotatingFileHandler))
    assert (handler.maxBytes, handler.backupCount) == (2000, 3)
    for number in range(100):
        file_logging_app.logger.info("log line number %s with some padding text", number)
    names = sorted(p.name for p in (tmp_path / "logs").iterdir())
    assert names[0] == "microblog.log" and "microblog.log.1" in names


def test_log_directory_failure_does_not_break_startup(tmp_path):
    blocker = tmp_path / "file"
    blocker.write_text("not a directory")

    class BadLogConfig(EnglishTestConfig):
        TESTING = False
        LOG_DIR = str(blocker / "logs")

    assert create_app(BadLogConfig) is not None


def test_proxy_headers_are_trusted_only_when_configured(app):
    class ProxiedConfig(EnglishTestConfig):
        PROXY_FIX_HOPS = 1

    proxied = create_app(ProxiedConfig)

    @proxied.route("/where")
    def where():
        return url_for("main.index", _external=True)

    headers = {"X-Forwarded-Proto": "https", "X-Forwarded-Host": "blog.example.org"}
    assert proxied.test_client().get("/where", headers=headers).get_data(as_text=True) == (
        "https://blog.example.org/index"
    )


def test_untrusted_host_is_rejected_when_trusted_hosts_are_configured():
    class HostConfig(EnglishTestConfig):
        TRUSTED_HOSTS = ["blog.example.org"]

    client = create_app(HostConfig).test_client()
    assert client.get("/healthz", base_url="http://blog.example.org").status_code == 200
    assert client.get("/healthz", base_url="http://evil.example").status_code == 400


def test_every_template_compiles(app):
    names = app.jinja_env.list_templates(extensions=["html", "txt"])
    assert len(names) > 20
    for name in names:
        app.jinja_env.get_template(name)


def test_forbidden_page(app):
    from flask import abort

    @app.route("/forbidden")
    def forbidden():
        abort(403)

    response = app.test_client().get("/forbidden", headers={"Accept": "text/html"})
    assert response.status_code == 403 and "Access denied" in response.get_data(as_text=True)


def test_container_health_check_uses_a_trusted_host():
    """With TRUSTED_HOSTS set, a health check addressed to 127.0.0.1 gets 400 and the container
    is reported unhealthy; the check must present the internal service name instead."""
    dockerfile = (Path(__file__).resolve().parent.parent / "Dockerfile").read_text()
    health = dockerfile.split("HEALTHCHECK", 1)[1].split("\n\n", 1)[0]
    assert "'Host': 'web'" in health
