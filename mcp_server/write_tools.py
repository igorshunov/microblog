"""Tools that change Microblog data on behalf of the token's owner."""

from typing import Any

from mcp.server.mcpserver import Context

from mcp_server.api import MicroblogAPI
from mcp_server.auth import token_from_context
from mcp_server.params import Text, Username
from mcp_server.shape import shape_message, shape_post, shape_user


class WriteTools:
    names = ("create_post", "follow", "unfollow", "send_message")

    def __init__(self, api: MicroblogAPI):
        self.api = api

    async def create_post(self, ctx: Context, text: Text) -> dict[str, Any]:
        """Publish a new post as me, up to 280 characters (опубликовать запись)."""
        payload = await self.api.post("/posts", token_from_context(ctx), {"body": text})
        return shape_post(payload)

    async def follow(self, ctx: Context, username: Username) -> dict[str, Any]:
        """Follow a user; following twice is harmless (подписаться)."""
        token = token_from_context(ctx)
        user = await self.api.user_by_name(token, username)
        return shape_user(await self.api.post(f"/users/{user['id']}/follow", token))

    async def unfollow(self, ctx: Context, username: Username) -> dict[str, Any]:
        """Stop following a user (отписаться)."""
        token = token_from_context(ctx)
        user = await self.api.user_by_name(token, username)
        payload = await self.api.request("DELETE", f"/users/{user['id']}/follow", token)
        return shape_user(payload)

    async def send_message(self, ctx: Context, username: Username, text: Text) -> dict[str, Any]:
        """Send a private message to a user (личное сообщение)."""
        token = token_from_context(ctx)
        user = await self.api.user_by_name(token, username)
        payload = await self.api.post(f"/users/{user['id']}/messages", token, {"body": text})
        return shape_message(payload)
