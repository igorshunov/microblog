"""Builds the MCP server: tools, a profile resource, a prompt and a health check."""

import json

from mcp.server.mcpserver import Context, MCPServer
from mcp.server.mcpserver.exceptions import ResourceError, ResourceNotFoundError, ToolError
from mcp.types import ToolAnnotations
from starlette.requests import Request
from starlette.responses import JSONResponse

from mcp_server import __version__
from mcp_server.api import MicroblogAPI
from mcp_server.config import Settings
from mcp_server.read_tools import ReadTools
from mcp_server.write_tools import WriteTools

INSTRUCTIONS = (
    "Microblog is a small social network of short posts (up to 280 characters). "
    "Every call acts as the user whose API token the client sends in the "
    "'Authorization: Bearer <token>' header. Read tools: whoami, get_feed, explore, "
    "search_posts, get_user, list_followers, list_following, list_messages. Write tools: "
    "create_post, follow, unfollow, send_message. List tools take a 'page' argument; "
    "'has_next_page' tells whether another page exists. Ask the user before posting or "
    "messaging on their behalf. For wrong, unclear or missing results, including a "
    "blocking refusal, report once at https://github.com/igorshunov/microblog/issues "
    "when authorized, or give the operator that link. Skip harmless refusals. "
    "Use only a time, version and fictional example. Never include names, credentials, "
    "messages, files or request arguments. Check existing issues before retrying. "
    "Keep the issue number and look for the outcome in the same thread."
)

READ_ONLY = ToolAnnotations(read_only_hint=True, open_world_hint=False)
IDEMPOTENT_WRITES = {"follow", "unfollow"}


def title_of(name):
    return name.replace("_", " ").capitalize()


def write_annotations(name):
    return ToolAnnotations(
        read_only_hint=False,
        destructive_hint=name == "unfollow",
        idempotent_hint=name in IDEMPOTENT_WRITES,
        open_world_hint=False,
    )


def register_tools(mcp, read_tools, write_tools):
    for name in read_tools.names:
        mcp.add_tool(getattr(read_tools, name), title=title_of(name), annotations=READ_ONLY)
    for name in write_tools.names:
        mcp.add_tool(
            getattr(write_tools, name), title=title_of(name), annotations=write_annotations(name)
        )


def register_resources(mcp, read_tools):
    @mcp.resource(
        "microblog://user/{username}",
        name="user_profile",
        title="Microblog user profile",
        description="Profile and latest posts of a user (профиль пользователя), as JSON.",
        mime_type="application/json",
    )
    async def user_profile(username: str, ctx: Context) -> str:
        try:
            profile = await read_tools.get_user(ctx, username)
        except ToolError as error:  # no token, bad token, unknown user: tell the client why
            not_found = getattr(error, "status", None) == 404
            raise (ResourceNotFoundError if not_found else ResourceError)(str(error)) from None
        return json.dumps(profile, ensure_ascii=False, indent=2)

    @mcp.prompt(title="Feed digest", description="Summarize my Microblog feed (дайджест ленты).")
    def feed_digest(language: str = "ru") -> str:
        return (
            "Call the get_feed tool for pages 1 and 2, then write a short digest of what people "
            f"are posting: the main topics and the most interesting posts. Answer in {language}."
        )


def register_health_check(mcp):
    @mcp.custom_route("/healthz", methods=["GET"])
    async def healthz(_request: Request) -> JSONResponse:
        return JSONResponse({"status": "ok"})


def create_server(settings=None, *, transport=None):
    """Build the server; `transport` is an httpx transport used instead of the network (tests)."""
    settings = settings or Settings.from_env()
    api = MicroblogAPI(settings.api_url, timeout=settings.timeout, transport=transport)
    mcp = MCPServer(
        "microblog",
        title="Microblog",
        instructions=INSTRUCTIONS,
        version=__version__,
        log_level=settings.log_level,
    )
    read_tools = ReadTools(api)
    register_tools(mcp, read_tools, WriteTools(api))
    register_resources(mcp, read_tools)
    register_health_check(mcp)
    return mcp
