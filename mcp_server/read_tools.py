"""Tools that only read Microblog data. Every call is made with the caller's own API token."""

from typing import Any

from mcp.server.mcpserver import Context

from mcp_server.api import MicroblogAPI
from mcp_server.auth import token_from_context
from mcp_server.params import Page, Query, Username
from mcp_server.shape import shape_message, shape_page, shape_post, shape_user

RECENT_POSTS = 5


class ReadTools:
    names = (
        "whoami",
        "get_feed",
        "explore",
        "search_posts",
        "get_user",
        "list_followers",
        "list_following",
        "list_messages",
    )

    def __init__(self, api: MicroblogAPI):
        self.api = api

    async def whoami(self, ctx: Context) -> dict[str, Any]:
        """Show the Microblog account the token belongs to (кто я): username, e-mail, counters."""
        return shape_user(await self.api.get("/me", token_from_context(ctx)))

    async def get_feed(self, ctx: Context, page: Page = 1) -> dict[str, Any]:
        """Home feed: my posts and posts of people I follow, newest first (моя лента)."""
        payload = await self.api.get("/feed", token_from_context(ctx), page=page)
        return shape_page(payload, shape_post)

    async def explore(self, ctx: Context, page: Page = 1) -> dict[str, Any]:
        """All posts of all users, newest first (обзор: все записи сайта)."""
        payload = await self.api.get("/posts", token_from_context(ctx), page=page)
        return shape_page(payload, shape_post)

    async def search_posts(self, ctx: Context, query: Query, page: Page = 1) -> dict[str, Any]:
        """Search posts by words, case-insensitive; stemming on PostgreSQL (поиск записей)."""
        payload = await self.api.get("/search/posts", token_from_context(ctx), q=query, page=page)
        return shape_page(payload, shape_post)

    async def get_user(self, ctx: Context, username: Username) -> dict[str, Any]:
        """A user's profile, whether I follow them, and their latest posts (профиль)."""
        token = token_from_context(ctx)
        user = await self.api.user_by_name(token, username)
        posts = await self.api.get(f"/users/{user['id']}/posts", token, per_page=RECENT_POSTS)
        return {**shape_user(user), "recent_posts": [shape_post(p) for p in posts["items"]]}

    async def list_followers(
        self, ctx: Context, username: Username, page: Page = 1
    ) -> dict[str, Any]:
        """Users who follow `username` (подписчики)."""
        token = token_from_context(ctx)
        user = await self.api.user_by_name(token, username)
        payload = await self.api.get(f"/users/{user['id']}/followers", token, page=page)
        return shape_page(payload, shape_user)

    async def list_following(
        self, ctx: Context, username: Username, page: Page = 1
    ) -> dict[str, Any]:
        """Users that `username` follows (на кого подписан)."""
        token = token_from_context(ctx)
        user = await self.api.user_by_name(token, username)
        payload = await self.api.get(f"/users/{user['id']}/following", token, page=page)
        return shape_page(payload, shape_user)

    async def list_messages(self, ctx: Context, page: Page = 1) -> dict[str, Any]:
        """My private messages (inbox), newest first; does not mark them read (мои сообщения)."""
        payload = await self.api.get("/messages", token_from_context(ctx), page=page)
        return shape_page(payload, shape_message)
