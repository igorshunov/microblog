"""Per-request authentication: the agent's Microblog API token comes in the Authorization header."""

from mcp.server.mcpserver.exceptions import ToolError

NO_TOKEN = (  # nosec B105 - an error message, not a credential
    "No API token. Configure your MCP client to send the header "
    "'Authorization: Bearer <token>' with a token created in Microblog "
    "(Profile -> Edit profile -> AI agent access (MCP)). "
    "Токен не передан: добавьте заголовок Authorization: Bearer <токен> в настройках MCP-клиента."
)


def parse_bearer(header):
    """Return the token of an `Authorization: Bearer <token>` header value, or None."""
    scheme, _, value = (header or "").strip().partition(" ")
    value = value.strip()
    return value if scheme.lower() == "bearer" and value else None


def token_from_context(ctx):
    """The token for the current MCP request; ToolError when the client sent none."""
    headers = ctx.headers or {}
    token = parse_bearer(headers.get("authorization"))
    if token is None:
        raise ToolError(NO_TOKEN)
    return token
