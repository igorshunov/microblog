"""The MCP server end to end inside one process: MCP client -> ASGI app -> REST API -> Flask app."""

import json

import httpx2
import pytest
from mcp import MCPError

from app.extensions import db
from app.models import Message, Post
from tests.mcp_support import make_server, mcp_client

pytestmark = pytest.mark.anyio

ALL_TOOLS = {
    "whoami": {},
    "get_feed": {},
    "explore": {},
    "search_posts": {"query": "flask"},
    "get_user": {"username": "bob"},
    "list_followers": {"username": "bob"},
    "list_following": {"username": "bob"},
    "list_messages": {},
    "create_post": {"text": "hello"},
    "follow": {"username": "bob"},
    "unfollow": {"username": "bob"},
    "send_message": {"username": "bob", "text": "hi"},
}


def token_of(headers):
    return headers["Authorization"].split()[1]


@pytest.fixture
def alice_token(alice, bearer):
    return token_of(bearer(alice))


@pytest.fixture
async def agent(app, alice_token):
    """An MCP client authenticated as alice."""
    async with mcp_client(app, alice_token) as client:
        yield client


def text_of(result):
    return result.content[0].text


async def ok(client, name, **arguments):
    result = await client.call_tool(name, arguments)
    assert not result.is_error, text_of(result)
    return result.structured_content


async def fails(client, name, **arguments):
    result = await client.call_tool(name, arguments)
    assert result.is_error
    return text_of(result)


async def test_server_lists_all_tools_with_schemas(agent):
    tools = {tool.name: tool for tool in (await agent.list_tools()).tools}
    assert set(tools) == set(ALL_TOOLS)
    assert tools["search_posts"].input_schema["required"] == ["query"]
    assert tools["send_message"].input_schema["required"] == ["username", "text"]
    assert tools["get_feed"].input_schema["properties"]["page"]["minimum"] == 1
    assert tools["whoami"].annotations.read_only_hint is True
    assert tools["create_post"].annotations.read_only_hint is False
    assert all(tool.description for tool in tools.values())


async def test_initialize_and_listing_work_without_a_token(app):
    async with mcp_client(app) as client:
        assert len((await client.list_tools()).tools) == len(ALL_TOOLS)
        assert "https://github.com/igorshunov/microblog/issues" in client.instructions
        assert "Skip harmless refusals" in client.instructions


async def test_whoami(agent, alice):
    me = await ok(agent, "whoami")
    assert me["username"] == "alice" and me["email"] == alice.email
    assert me["post_count"] == 0 and "_links" not in me


@pytest.mark.parametrize("name", sorted(ALL_TOOLS))
async def test_every_tool_asks_for_a_token(app, name):
    async with mcp_client(app) as client:
        message = await fails(client, name, **ALL_TOOLS[name])
    assert "No API token" in message and "Bearer" in message


async def test_non_bearer_authorization_is_rejected(app, alice):
    async with mcp_client(app, headers={"Authorization": "Basic YWxpY2U6cGFzc3dvcmQxMjM="}) as c:
        assert "No API token" in await fails(c, "whoami")


async def test_unknown_or_revoked_token_gives_a_clear_error(app, alice, bearer):
    token = token_of(bearer(alice))
    alice.revoke_token()
    db.session.commit()
    async with mcp_client(app, token) as client:
        message = await fails(client, "whoami")
    assert "invalid, expired or revoked" in message
    assert token not in message


async def test_get_feed_shows_own_and_followed_posts(agent, alice, bob, make_user, make_post):
    carol = make_user("carol")
    alice.follow(bob)
    make_post(alice, "mine")
    make_post(bob, "from bob")
    make_post(carol, "not followed")
    feed = await ok(agent, "get_feed")
    assert {post["text"] for post in feed["items"]} == {"mine", "from bob"}
    assert set(feed["items"][0]) == {"id", "author", "text", "timestamp"}
    assert (feed["page"], feed["total_items"], feed["has_next_page"]) == (1, 2, False)


async def test_get_feed_is_paginated(agent, alice, make_post):
    for number in range(12):
        make_post(alice, f"post {number}")
    first = await ok(agent, "get_feed")
    second = await ok(agent, "get_feed", page=2)
    assert len(first["items"]) == 10 and first["has_next_page"] is True
    assert len(second["items"]) == 2 and second["has_next_page"] is False
    assert second["total_pages"] == 2


async def test_explore_lists_every_post(agent, alice, bob, make_post):
    make_post(alice, "a")
    make_post(bob, "b")
    posts = await ok(agent, "explore")
    assert {post["author"] for post in posts["items"]} == {"alice", "bob"}


async def test_search_posts_in_russian_and_english(agent, bob, make_post):
    make_post(bob, "Изучаю Flask и PostgreSQL")
    make_post(bob, "Погода сегодня хорошая")
    found = await ok(agent, "search_posts", query="flask")
    assert [post["text"] for post in found["items"]] == ["Изучаю Flask и PostgreSQL"]
    found = await ok(agent, "search_posts", query="погода")
    assert found["total_items"] == 1
    assert (await ok(agent, "search_posts", query="nothing-like-this"))["items"] == []


async def test_search_rejects_an_empty_query(agent):
    assert "validation error" in await fails(agent, "search_posts", query="")


async def test_get_user_has_profile_follow_flag_and_recent_posts(agent, alice, bob, make_post):
    bob.about_me = "student"
    for number in range(7):
        make_post(bob, f"bob post {number}")
    alice.follow(bob)
    db.session.commit()
    profile = await ok(agent, "get_user", username="bob")
    assert profile["username"] == "bob" and profile["about_me"] == "student"
    assert profile["is_following"] is True and profile["post_count"] == 7
    assert len(profile["recent_posts"]) == 5
    assert profile["recent_posts"][0]["text"] == "bob post 6"


async def test_get_user_unknown_name_is_a_tool_error(agent):
    message = await fails(agent, "get_user", username="ghost")
    assert "404" in message and "Not Found" in message


async def test_followers_and_following(agent, alice, bob, make_user):
    carol = make_user("carol")
    alice.follow(bob)
    carol.follow(bob)
    db.session.commit()
    followers = await ok(agent, "list_followers", username="bob")
    assert {user["username"] for user in followers["items"]} == {"alice", "carol"}
    following = await ok(agent, "list_following", username="alice")
    assert [user["username"] for user in following["items"]] == ["bob"]
    assert (await ok(agent, "list_following", username="bob"))["items"] == []


async def test_create_post_is_saved_for_the_token_owner(agent, alice):
    post = await ok(agent, "create_post", text="  Привет из MCP  ")
    assert post["author"] == "alice" and post["text"] == "Привет из MCP"
    assert db.session.scalar(db.select(Post)).user_id == alice.id


@pytest.mark.parametrize("text", ["", "x" * 281])
async def test_create_post_validates_the_length(agent, text):
    assert "validation error" in await fails(agent, "create_post", text=text)
    assert db.session.scalar(db.select(Post)) is None


async def test_follow_and_unfollow(agent, alice, bob):
    followed = await ok(agent, "follow", username="bob")
    assert followed["is_following"] is True and alice.is_following(bob)
    assert (await ok(agent, "follow", username="bob"))["is_following"] is True
    unfollowed = await ok(agent, "unfollow", username="bob")
    assert unfollowed["is_following"] is False and not alice.is_following(bob)


async def test_follow_errors(agent):
    assert "yourself" in await fails(agent, "follow", username="alice")
    assert "Not Found" in await fails(agent, "follow", username="ghost")


async def test_send_message_and_read_it_as_the_recipient(app, agent, bob, bearer):
    sent = await ok(agent, "send_message", username="bob", text="Привет, Боб!")
    assert (sent["from"], sent["to"], sent["text"]) == ("alice", "bob", "Привет, Боб!")
    assert db.session.scalar(db.select(Message)).recipient_id == bob.id
    async with mcp_client(app, token_of(bearer(bob))) as bob_agent:
        inbox = await ok(bob_agent, "list_messages")
    assert [(m["from"], m["text"]) for m in inbox["items"]] == [("alice", "Привет, Боб!")]
    assert (await ok(agent, "list_messages"))["items"] == []


async def test_send_message_validation_and_unknown_user(agent, bob):
    assert "validation error" in await fails(agent, "send_message", username="bob", text="")
    assert "Not Found" in await fails(agent, "send_message", username="ghost", text="hi")
    assert db.session.scalar(db.select(Message)) is None


async def test_each_request_uses_its_own_token(app, alice, bob, bearer):
    """Two clients with different tokens never see each other's identity."""
    alice_client = mcp_client(app, token_of(bearer(alice)))
    bob_client = mcp_client(app, token_of(bearer(bob)))
    async with alice_client as first, bob_client as second:
        assert (await ok(first, "whoami"))["username"] == "alice"
        assert (await ok(second, "whoami"))["username"] == "bob"
        assert (await ok(first, "whoami"))["username"] == "alice"


async def test_user_resource(agent, bob, make_post):
    make_post(bob, "hello from bob")
    templates = (await agent.list_resource_templates()).resource_templates
    assert [t.uri_template for t in templates] == ["microblog://user/{username}"]
    contents = (await agent.read_resource("microblog://user/bob")).contents
    profile = json.loads(contents[0].text)
    assert profile["username"] == "bob"
    assert profile["recent_posts"][0]["text"] == "hello from bob"


async def test_user_resource_errors(app, agent):
    with pytest.raises(MCPError, match="Not Found"):
        await agent.read_resource("microblog://user/ghost")
    async with mcp_client(app) as anonymous:
        with pytest.raises(MCPError, match="No API token"):
            await anonymous.read_resource("microblog://user/alice")


async def test_feed_digest_prompt(agent):
    assert [p.name for p in (await agent.list_prompts()).prompts] == ["feed_digest"]
    prompt = await agent.get_prompt("feed_digest", {"language": "ru"})
    assert "get_feed" in prompt.messages[0].content.text


async def test_token_never_reaches_the_logs(app, alice, bearer, caplog):
    caplog.set_level("DEBUG")
    token = token_of(bearer(alice))
    async with mcp_client(app, token) as client:
        await ok(client, "whoami")
        await ok(client, "create_post", text="log check")
    assert token not in caplog.text


async def test_health_check_route(app):
    asgi = make_server(app).streamable_http_app(stateless_http=True, json_response=True)
    http = httpx2.AsyncClient(transport=httpx2.ASGITransport(app=asgi))
    async with asgi.router.lifespan_context(asgi), http:
        reply = await http.get("http://127.0.0.1:8200/healthz")
    assert reply.status_code == 200 and reply.json() == {"status": "ok"}
