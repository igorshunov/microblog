"""Custom error pages for browsers and JSON errors for API clients."""

from uuid import uuid4

from flask import current_app, g, render_template, request
from werkzeug.exceptions import HTTPException

from app.api.errors import error_response
from app.errors import bp
from app.extensions import db

ERROR_PAGES = {400: "errors/400.html", 403: "errors/403.html", 404: "errors/404.html"}
FEEDBACK_URL = "https://github.com/igorshunov/microblog/issues"


@bp.app_context_processor
def feedback_contact():
    return {"feedback_url": FEEDBACK_URL}


@bp.after_app_request
def feedback_headers(response):
    """Keep JSON payloads unchanged, including on expected authorization failures."""
    if request.path.startswith("/api/") or response.status_code >= 500:
        response.headers.add(
            "Link", f'<{FEEDBACK_URL}>; rel="help"; title="Report wrong or missing results"'
        )
    if getattr(g, "error_ref", None):
        response.headers["X-Request-ID"] = g.error_ref
    return response


def wants_json_response():
    if request.path.startswith("/api/"):
        return True
    accepted = request.accept_mimetypes
    return accepted["application/json"] >= accepted["text/html"]


def respond(status_code, template):
    if wants_json_response():
        return error_response(status_code)
    return render_template(template, title=str(status_code)), status_code


@bp.app_errorhandler(500)
def internal_error(_error):
    db.session.rollback()  # a failed transaction must not poison the next request
    g.error_ref = uuid4().hex
    current_app.logger.error("HTTP 500 reference %s", g.error_ref)
    return respond(500, "errors/500.html")


@bp.app_errorhandler(HTTPException)
def http_error(error):
    """400, 403, 404, 405, ...: a page for browsers, JSON for API clients."""
    template = ERROR_PAGES.get(error.code)
    if template is None and not wants_json_response():
        return error  # no custom page: keep Werkzeug's default response
    return respond(error.code, template)
