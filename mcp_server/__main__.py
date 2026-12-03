"""Run the server: `python -m mcp_server` (Streamable HTTP, stateless, path /mcp by default)."""

import logging

from dotenv import load_dotenv

from mcp_server.config import Settings
from mcp_server.server import create_server


def main():
    load_dotenv()  # a local .env is optional; in Docker the variables come from compose
    settings = Settings.from_env()
    logging.basicConfig(
        level=settings.log_level, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
    )
    # Request headers (and so the Bearer token) are never logged, only URLs and status codes.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    create_server(settings).run(
        "streamable-http",
        host=settings.host,
        port=settings.port,
        streamable_http_path=settings.path,
        stateless_http=True,
        json_response=True,
        transport_security=settings.transport_security(),
    )


if __name__ == "__main__":
    main()
