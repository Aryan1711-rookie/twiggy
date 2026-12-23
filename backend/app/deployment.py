"""Explicit production origins and MCP hosts. Local dev stays supported."""
import os
from urllib.parse import urlsplit

from mcp.server.transport_security import TransportSecuritySettings


def _csv(name):
    return [part.strip() for part in os.getenv(name, "").split(",") if part.strip()]


def frontend_origins():
    local = [
        "http://localhost:5173", "http://127.0.0.1:5173",
        "http://localhost:4173", "http://127.0.0.1:4173",
    ]
    origins = []
    for origin in _csv("TWIGGY_FRONTEND_ORIGINS"):
        origin = origin.rstrip("/")
        parsed = urlsplit(origin)
        if (parsed.scheme not in {"https", "http"} or not parsed.hostname
                or parsed.path or parsed.query or parsed.fragment
                or parsed.username or parsed.password or "*" in origin):
            raise ValueError("TWIGGY_FRONTEND_ORIGINS must contain exact HTTP(S) origins")
        origins.append(origin)
    return list(dict.fromkeys(local + origins))


def mcp_transport_security():
    local_hosts = ["127.0.0.1", "localhost", "[::1]"]
    public_hosts = _csv("TWIGGY_MCP_PUBLIC_HOSTS")
    render_host = os.getenv("RENDER_EXTERNAL_HOSTNAME", "").strip()
    if render_host:
        public_hosts.append(render_host)
    hosts = [entry for host in local_hosts for entry in [host, host + ":*"]]
    origins = [entry for host in local_hosts for entry in [
        "http://" + host, "http://" + host + ":*",
    ]]
    for host in public_hosts:
        if (not host or any(c in host for c in "/:*?#@ ") or not host.isascii()):
            raise ValueError("MCP public hosts must be hostnames, without scheme or port")
        hosts.extend([host, host + ":443"])
        origins.append("https://" + host)
    return TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=list(dict.fromkeys(hosts)),
        allowed_origins=list(dict.fromkeys(origins)),
    )
