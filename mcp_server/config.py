"""MCP server settings. Everything comes from environment variables; no Flask imports."""

import os
from dataclasses import dataclass

from mcp.server.transport_security import TransportSecuritySettings

DEFAULT_API_URL = "http://127.0.0.1:5000/api"
LOOPBACK_HOSTS = ("127.0.0.1", "localhost", "[::1]")


def env_str(name, default):
    """Like os.environ.get, but a blank value counts as unset (docker compose passes '')."""
    return os.environ.get(name, "").strip() or default


def env_list(name):
    return tuple(item.strip() for item in env_str(name, "").split(",") if item.strip())


@dataclass(frozen=True)
class Settings:
    api_url: str = DEFAULT_API_URL
    host: str = "127.0.0.1"
    port: int = 8200
    path: str = "/mcp"
    timeout: float = 10.0
    allowed_hosts: tuple[str, ...] = ()
    log_level: str = "INFO"

    @classmethod
    def from_env(cls):
        return cls(
            api_url=env_str("MICROBLOG_API_URL", DEFAULT_API_URL).rstrip("/"),
            host=env_str("MCP_HOST", cls.host),
            port=int(env_str("MCP_PORT", cls.port)),
            path="/" + env_str("MCP_PATH", cls.path).lstrip("/"),
            timeout=float(env_str("MICROBLOG_API_TIMEOUT", cls.timeout)),
            allowed_hosts=env_list("MCP_ALLOWED_HOSTS"),
            log_level=env_str("LOG_LEVEL", cls.log_level).upper(),
        )

    def transport_security(self):
        """Host-header allow-list (DNS rebinding protection), or None to keep the SDK default.

        The SDK protects loopback binds on its own; behind a reverse proxy name the public
        host names in MCP_ALLOWED_HOSTS and loopback is allowed as well (health checks).
        """
        if not self.allowed_hosts:
            return None
        hosts = [*self.allowed_hosts, *LOOPBACK_HOSTS]
        return TransportSecuritySettings(
            enable_dns_rebinding_protection=True,
            allowed_hosts=[*hosts, *(f"{host}:*" for host in hosts)],
            allowed_origins=[f"https://{host}" for host in self.allowed_hosts],
        )
