"""MCP server for Microblog.

A separate process that lets AI agents (Claude Code, Claude Desktop, any MCP client) use the
service. It never touches the database or imports the Flask app: everything goes through the
REST API over HTTP, with the user's own API token forwarded on every call.
"""

__version__ = "1.0.0"
