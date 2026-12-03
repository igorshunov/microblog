"""Custom error pages for browsers and JSON errors for API clients."""

from flask import render_template, request
from werkzeug.exceptions import HTTPException

from app.api.errors import error_response
from app.errors import bp
from app.extensions import db

ERROR_PAGES = {400: "errors/400.html", 403: "errors/403.html", 404: "errors/404.html"}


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
    return respond(500, "errors/500.html")


@bp.app_errorhandler(HTTPException)
def http_error(error):
    """400, 403, 404, 405, ...: a page for browsers, JSON for API clients."""
    template = ERROR_PAGES.get(error.code)
    if template is None and not wants_json_response():
        return error  # no custom page: keep Werkzeug's default response
    return respond(error.code, template)
