"""Small pieces of the MCP server: settings, token parsing, API client errors, shaping."""

from types import SimpleNamespace

import httpx
import pytest
from mcp.server.mcpserver.exceptions import ToolError

from mcp_server.api import ApiError, MicroblogAPI
from mcp_server.auth import parse_bearer, token_from_context
from mcp_server.config import DEFAULT_API_URL, Settings
from mcp_server.shape import shape_page, shape_user

pytestmark = pytest.mark.anyio


def api_with(handler, base_url="http://web:8000/api"):
    return MicroblogAPI(base_url, transport=httpx.MockTransport(handler))


# --- settings ---------------------------------------------------------------------------------


def test_settings_defaults(monkeypatch):
    for name in ("MICROBLOG_API_URL", "MCP_HOST", "MCP_PORT", "MCP_PATH", "MCP_ALLOWED_HOSTS"):
        monkeypatch.delenv(name, raising=False)
    settings = Settings.from_env()
    assert settings.api_url == DEFAULT_API_URL
    assert (settings.host, settings.port, settings.path) == ("127.0.0.1", 8200, "/mcp")
    assert settings.transport_security() is None


def test_settings_from_environment(monkeypatch):
    monkeypatch.setenv("MICROBLOG_API_URL", "http://web:8000/api/")
    monkeypatch.setenv("MCP_HOST", "0.0.0.0")
    monkeypatch.setenv("MCP_PORT", "9000")
    monkeypatch.setenv("MCP_PATH", "agents")
    monkeypatch.setenv("MCP_ALLOWED_HOSTS", "blog.example.org, other.example.org,")
    settings = Settings.from_env()
    assert settings.api_url == "http://web:8000/api"
    assert (settings.host, settings.port, settings.path) == ("0.0.0.0", 9000, "/agents")
    assert settings.allowed_hosts == ("blog.example.org", "other.example.org")


def test_blank_variables_count_as_unset(monkeypatch):
    monkeypatch.setenv("MCP_PORT", "")
    monkeypatch.setenv("MICROBLOG_API_URL", "  ")
    settings = Settings.from_env()
    assert settings.port == 8200 and settings.api_url == DEFAULT_API_URL


def test_allowed_hosts_enable_dns_rebinding_protection():
    security = Settings(allowed_hosts=("blog.example.org",)).transport_security()
    assert security.enable_dns_rebinding_protection is True
    assert "blog.example.org" in security.allowed_hosts
    assert "127.0.0.1:*" in security.allowed_hosts
    assert security.allowed_origins == ["https://blog.example.org"]


# --- Authorization header ---------------------------------------------------------------------


@pytest.mark.parametrize(
    ("header", "token"),
    [
        ("Bearer abc123", "abc123"),
        ("bearer   abc123  ", "abc123"),
        ("BEARER abc_DEF-9", "abc_DEF-9"),
        ("Bearer", None),
        ("Bearer   ", None),
        ("Basic YWxpY2U6cGFzcw==", None),
        ("abc123", None),
        ("", None),
        (None, None),
    ],
)
def test_parse_bearer(header, token):
    assert parse_bearer(header) == token


def test_token_from_context_reads_the_request_headers():
    ctx = SimpleNamespace(headers={"authorization": "Bearer secret-token"})
    assert token_from_context(ctx) == "secret-token"


@pytest.mark.parametrize("headers", [None, {}, {"authorization": "Basic x"}])
def test_token_from_context_without_a_token_is_a_tool_error(headers):
    with pytest.raises(ToolError, match="No API token"):
        token_from_context(SimpleNamespace(headers=headers))


# --- REST client ------------------------------------------------------------------------------


async def test_api_forwards_the_token_and_joins_the_base_path():
    seen = {}

    def handler(request):
        seen["url"] = str(request.url)
        seen["auth"] = request.headers["authorization"]
        return httpx.Response(200, json={"ok": True})

    assert await api_with(handler).get("/users/1", "tok-1", page=2) == {"ok": True}
    assert seen == {"url": "http://web:8000/api/users/1?page=2", "auth": "Bearer tok-1"}


async def test_api_user_lookup_quotes_the_username():
    seen = []
    api = api_with(
        lambda request: seen.append(request.url.raw_path) or httpx.Response(200, json={})
    )
    await api.user_by_name("tok", "a b?#")
    assert seen == [b"/api/users/by-username/a%20b%3F%23"]


async def test_api_sends_json_bodies_and_accepts_empty_responses():
    def handler(request):
        assert request.read() == b'{"body":"hi"}'
        return httpx.Response(204)

    assert await api_with(handler).post("/posts", "tok", {"body": "hi"}) == {}


@pytest.mark.parametrize(
    ("response", "needle"),
    [
        (httpx.Response(401, json={"error": "Unauthorized"}), "invalid, expired or revoked"),
        (httpx.Response(404, json={"error": "Not Found"}), "404: Not Found"),
        (
            httpx.Response(400, json={"error": "Bad Request", "message": "body too long"}),
            "body too long",
        ),
        (httpx.Response(500, text="<html>boom</html>"), "500: request failed"),
        (httpx.Response(502, content=b""), "502: request failed"),
    ],
)
async def test_api_errors_become_readable_tool_errors(response, needle):
    with pytest.raises(ApiError, match=needle) as caught:
        await api_with(lambda request: response).get("/me", "tok")
    assert isinstance(caught.value, ToolError)
    assert caught.value.status == response.status_code


async def test_api_unreachable_and_timeout_do_not_leak_the_token():
    def refuse(request):
        raise httpx.ConnectError("boom", request=request)

    def stall(request):
        raise httpx.ReadTimeout("slow", request=request)

    with pytest.raises(ApiError, match="unreachable") as unreachable:
        await api_with(refuse).get("/me", "super-secret")
    with pytest.raises(ApiError, match="in time") as slow:
        await api_with(stall).get("/me", "super-secret")
    assert (unreachable.value.status, slow.value.status) == (503, 504)
    assert "super-secret" not in f"{unreachable.value}{slow.value}"


async def test_api_success_with_non_object_json_is_empty():
    assert await api_with(lambda request: httpx.Response(200, json=[1, 2])).get("/x", "t") == {}


# --- shaping ----------------------------------------------------------------------------------


def test_shape_user_keeps_optional_fields_only_when_present():
    raw = {
        "username": "bob",
        "about_me": None,
        "last_seen": None,
        "post_count": 1,
        "follower_count": 2,
        "following_count": 3,
        "id": 7,
        "_links": {},
    }
    assert "email" not in shape_user(raw) and "id" not in shape_user(raw)
    assert shape_user({**raw, "is_following": True, "email": "b@x"})["is_following"] is True


def test_shape_page():
    payload = {
        "items": [{"n": 1}, {"n": 2}],
        "_meta": {"page": 2, "per_page": 2, "total_pages": 3, "total_items": 5},
        "_links": {"self": "/a", "next": "/b", "prev": "/c"},
    }
    page = shape_page(payload, lambda item: item["n"])
    assert page == {
        "items": [1, 2],
        "page": 2,
        "total_pages": 3,
        "total_items": 5,
        "has_next_page": True,
    }
