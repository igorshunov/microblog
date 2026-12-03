from flask import Blueprint

bp = Blueprint("main", __name__)

from app.main import agent_access, messages, routes  # noqa: E402, F401
