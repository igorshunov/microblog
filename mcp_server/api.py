"""Async client for the Microblog REST API. The user's token is passed per call, never stored."""

from urllib.parse import quote

import httpx
from mcp.server.mcpserver.exceptions import ToolError

TOKEN_HELP = (  # nosec B105 - a help message, not a credential
    "Create a new token in Microblog: Profile -> Edit profile -> AI agent access (MCP) "
    "(создайте новый токен: Профиль -> Редактирование профиля -> Доступ для AI-агентов)."
)


class ApiError(ToolError):
    """The REST API refused the request or is unreachable (the agent sees it as a tool error)."""

    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def error_message(status, payload):
    if status == 401:
        return f"The API token is invalid, expired or revoked (HTTP 401). {TOKEN_HELP}"
    detail = payload.get("message") or payload.get("error") if isinstance(payload, dict) else None
    return f"Microblog API error {status}: {detail or 'request failed'}"


def parse_response(response):
    """Return the JSON object of a successful response or raise ApiError."""
    try:
        payload = response.json() if response.content else {}
    except ValueError:
        payload = None
    if response.is_success:
        return payload if isinstance(payload, dict) else {}
    raise ApiError(response.status_code, error_message(response.status_code, payload))


class MicroblogAPI:
    def __init__(self, base_url, *, timeout=10.0, transport=None):
        # `transport` lets tests route calls straight into the Flask app instead of the network.
        self._client = httpx.AsyncClient(
            base_url=base_url.rstrip("/") + "/",
            timeout=timeout,
            transport=transport,
            headers={"Accept": "application/json", "User-Agent": "microblog-mcp"},
        )

    async def request(self, method, path, token, **kwargs):
        """Call the API as the token owner; kwargs (params, json) go to httpx unchanged."""
        try:
            response = await self._client.request(
                method,
                path.lstrip("/"),
                headers={"Authorization": f"Bearer {token}"},
                **kwargs,
            )
        except httpx.TimeoutException:
            raise ApiError(504, "The Microblog API did not answer in time.") from None
        except httpx.HTTPError:
            raise ApiError(503, "The Microblog API is unreachable.") from None
        return parse_response(response)

    async def get(self, path, token, **params):
        return await self.request("GET", path, token, params=params or None)

    async def post(self, path, token, json=None):
        return await self.request("POST", path, token, json=json)

    async def user_by_name(self, token, username):
        """Profile by username (the REST API addresses users by numeric id)."""
        return await self.get(f"/users/by-username/{quote(username, safe='')}", token)

    async def aclose(self):
        await self._client.aclose()
