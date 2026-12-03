"""Helpers that run the real MCP server against the real Flask app, all in-process."""

from contextlib import asynccontextmanager

import httpx
import httpx2
from mcp import Client
from mcp.client.streamable_http import streamable_http_client

from mcp_server.config import Settings
from mcp_server.server import create_server

API_URL = "http://microblog.test/api"
MCP_URL = "http://127.0.0.1:8200/mcp"


class FlaskBridge(httpx.AsyncBaseTransport):
    """Send the MCP server's REST calls straight into the Flask WSGI app (no network)."""

    def __init__(self, flask_app):
        self._wsgi = httpx.WSGITransport(app=flask_app)

    async def handle_async_request(self, request):
        sync_request = httpx.Request(
            request.method, request.url, headers=request.headers, content=await request.aread()
        )
        response = self._wsgi.handle_request(sync_request)
        return httpx.Response(
            response.status_code, headers=response.headers, content=response.read()
        )


def make_server(flask_app, **overrides):
    settings = Settings(api_url=API_URL, **overrides)
    return create_server(settings, transport=FlaskBridge(flask_app))


@asynccontextmanager
async def mcp_client(flask_app, token=None, headers=None):
    """An MCP client talking Streamable HTTP to the ASGI app; `token` goes in Authorization."""
    server = make_server(flask_app)
    asgi = server.streamable_http_app(
        streamable_http_path="/mcp", stateless_http=True, json_response=True
    )
    headers = headers or ({"Authorization": f"Bearer {token}"} if token else {})
    http = httpx2.AsyncClient(
        transport=httpx2.ASGITransport(app=asgi), headers=headers, follow_redirects=True
    )
    transport = streamable_http_client(MCP_URL, http_client=http)
    async with asgi.router.lifespan_context(asgi), http, Client(transport) as client:
        yield client
