"""API access tokens for AI agents (MCP): create, show once, revoke.

The token is a normal REST API Bearer token with a long lifetime. Only its SHA-256 hash is
stored, so the plain value exists in exactly one response: the one that creates it.
"""

import json

from flask import current_app, flash, make_response, redirect, render_template, request, url_for
from flask_babel import _
from flask_login import current_user, login_required

from app.extensions import db
from app.main import bp
from app.main.forms import EditProfileForm

TOKEN_PLACEHOLDER = "<TOKEN>"  # nosec B105 - a placeholder shown in the help text
SECONDS_PER_DAY = 86400


def mcp_url():
    configured = current_app.config["MCP_PUBLIC_URL"]
    return configured or request.url_root.rstrip("/") + "/mcp"


def client_snippets(url, token):
    """Ready-to-copy configuration: Claude Code command and a generic JSON config."""
    header = f"Bearer {token}"
    command = f'claude mcp add --transport http microblog {url} --header "Authorization: {header}"'
    config = {
        "mcpServers": {
            "microblog": {"type": "http", "url": url, "headers": {"Authorization": header}}
        }
    }
    return command, json.dumps(config, indent=2, ensure_ascii=False)


def render_edit_profile(form=None, new_token=None):
    """The profile edit page with the "AI agent access" section; `new_token` is shown once."""
    if form is None:
        form = EditProfileForm(current_user.username, formdata=None, obj=current_user)
    command, json_config = client_snippets(mcp_url(), new_token or TOKEN_PLACEHOLDER)
    response = make_response(
        render_template(
            "edit_profile.html",
            title=_("Edit Profile"),
            form=form,
            new_token=new_token,
            command=command,
            json_config=json_config,
            token_days=current_app.config["MCP_TOKEN_TTL_DAYS"],
        )
    )
    if new_token:
        response.headers["Cache-Control"] = "no-store"
    return response


@bp.route("/agent_token", methods=["POST"])
@login_required
def create_agent_token():
    days = current_app.config["MCP_TOKEN_TTL_DAYS"]
    token = current_user.get_token(expires_in=days * SECONDS_PER_DAY)
    db.session.commit()
    return render_edit_profile(new_token=token)


@bp.route("/agent_token/revoke", methods=["POST"])
@login_required
def revoke_agent_token():
    current_user.revoke_token()
    db.session.commit()
    flash(_("The access token has been revoked."), "success")
    return redirect(url_for("main.edit_profile", _anchor="agent-access"))
