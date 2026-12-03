"""Connect to a running Microblog MCP server with the official MCP client and exercise it.

    uv run python scripts/mcp_client_check.py http://127.0.0.1:8200/mcp --token-file token.txt
    uv run python scripts/mcp_client_check.py https://<site>/mcp --token-file token.txt --write

Without --write only read tools are called. The token is read from --token-file or from the
MICROBLOG_TOKEN environment variable and is never printed. The last step calls a tool WITHOUT
a token to prove that the server refuses it with a clear error. Exit code 0 = all checks passed.
"""

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path

import httpx2
from mcp import Client
from mcp.client.streamable_http import streamable_http_client


def show(title, value):
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, indent=2)
    print(f"--- {title}\n{text}")


def read_token(args):
    if args.token_file:
        return Path(args.token_file).read_text().strip()
    return os.environ.get("MICROBLOG_TOKEN", "").strip()


def connect(url, token):
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    http = httpx2.AsyncClient(headers=headers, timeout=30)
    return Client(streamable_http_client(url, http_client=http))


async def call(client, name, **arguments):
    result = await client.call_tool(name, arguments)
    body = result.structured_content or result.content[0].text
    show(f"{name}({json.dumps(arguments, ensure_ascii=False)}) is_error={result.is_error}", body)
    return result


async def check_with_token(url, token, args):
    problems = []
    async with connect(url, token) as client:
        info = client.server_info
        show("initialize", {"server": info and info.name, "protocol": client.protocol_version})
        tools = (await client.list_tools()).tools
        show("tools/list", [tool.name for tool in tools])
        me = await call(client, "whoami")
        found = await call(client, "search_posts", query=args.query)
        if args.write:
            created = await call(client, "create_post", text=args.text)
            if created.is_error:
                problems.append("create_post failed")
        feed = await call(client, "get_feed")
        problems += [f"{r.content[0].text}" for r in (me, found, feed) if r.is_error]
    return problems


async def check_without_token(url):
    async with connect(url, None) as client:
        result = await call(client, "whoami")
    return [] if result.is_error else ["whoami without a token did not fail"]


async def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("url", help="MCP endpoint, e.g. http://127.0.0.1:8200/mcp")
    parser.add_argument("--token-file", help="file with the API token (or set MICROBLOG_TOKEN)")
    parser.add_argument("--query", default="flask", help="search words for search_posts")
    parser.add_argument("--write", action="store_true", help="also call create_post")
    parser.add_argument("--text", default="Post created by mcp_client_check.py")
    args = parser.parse_args()
    token = read_token(args)
    if not token:
        sys.exit("No token: use --token-file or MICROBLOG_TOKEN")
    problems = await check_with_token(args.url, token, args)
    problems += await check_without_token(args.url)
    show("result", "all checks passed" if not problems else f"FAILED: {problems}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
