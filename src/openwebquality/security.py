"""URL validation and SSRF protection.

Only public http(s) targets are allowed by default. Every redirect hop and
every extra URL (robots.txt, sitemap, llms.txt, links, bot probes) goes through
the same validation. Private and loopback targets require the explicit
``allow_private`` option, intended only for local tests and local fixtures.
"""

from __future__ import annotations

import ipaddress
import socket
from collections.abc import Callable, Iterable
from urllib.parse import urlsplit, urlunsplit

Resolver = Callable[[str, int], list[str]]


class SecurityError(ValueError):
    """Raised when a URL is not allowed by the audit security policy."""


def system_resolver(host: str, port: int) -> list[str]:
    infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    addresses: list[str] = []
    for info in infos:
        sockaddr = info[4]
        address = sockaddr[0]
        if address not in addresses:
            addresses.append(address)
    return addresses


def _is_blocked_ip(address: str) -> bool:
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        return True
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    return not ip.is_global or ip.is_multicast or ip.is_reserved or ip.is_unspecified


def normalize_url(url: str) -> str:
    """Normalize scheme/host casing, remove fragments and default paths."""
    parts = urlsplit(url.strip())
    scheme = parts.scheme.lower()
    host = (parts.hostname or "").lower()
    if not scheme or not host:
        raise SecurityError("URL must include a scheme and a hostname.")
    if parts.username is not None or parts.password is not None:
        raise SecurityError("URLs with embedded credentials are not allowed.")
    try:
        port = parts.port
    except ValueError as exc:
        raise SecurityError("URL has an invalid port.") from exc
    netloc = host
    if ":" in host and not host.startswith("["):
        netloc = f"[{host}]"
    if port and not ((scheme == "http" and port == 80) or (scheme == "https" and port == 443)):
        netloc = f"{netloc}:{port}"
    path = parts.path or "/"
    normalized = urlunsplit((scheme, netloc, path, parts.query, ""))
    return normalized


def validate_url(
    url: str,
    *,
    allow_private: bool = False,
    resolver: Resolver | None = None,
    resolve_cache: dict[str, list[str]] | None = None,
) -> str:
    """Validate a URL and return its normalized form.

    Raises SecurityError when the scheme, port, hostname or any resolved IP is
    not acceptable. DNS results are cached per audit to reduce lookups.
    """
    normalized = normalize_url(url)
    parts = urlsplit(normalized)
    scheme = parts.scheme
    if scheme not in ("http", "https"):
        raise SecurityError(f"Unsupported URL scheme: {scheme!r}. Only http and https are allowed.")
    host = parts.hostname or ""
    try:
        port = parts.port or (443 if scheme == "https" else 80)
    except ValueError as exc:
        raise SecurityError("URL has an invalid port.") from exc
    if allow_private:
        return normalized
    if port not in (80, 443):
        raise SecurityError("Only ports 80 and 443 are allowed.")
    if host in ("localhost", "localhost.localdomain") or host.endswith(".local"):
        raise SecurityError("Local hostnames are not allowed.")
    # Literal IP addresses: validate directly, no DNS lookup.
    try:
        literal = ipaddress.ip_address(host.strip("[]"))
    except ValueError:
        literal = None
    if literal is not None:
        if _is_blocked_ip(str(literal)):
            raise SecurityError("Private, loopback, link-local or reserved IP addresses are not allowed.")
        return normalized
    cache = resolve_cache if resolve_cache is not None else {}
    key = f"{host}:{port}"
    if key in cache:
        addresses = cache[key]
    else:
        lookup = resolver or system_resolver
        try:
            addresses = lookup(host, port)
        except OSError as exc:
            raise SecurityError(f"Could not resolve hostname: {host}") from exc
        cache[key] = addresses
    if not addresses:
        raise SecurityError(f"Hostname did not resolve to any address: {host}")
    for address in addresses:
        if _is_blocked_ip(address):
            raise SecurityError(
                "Target resolves to a private, loopback, link-local or reserved address and is blocked."
            )
    return normalized


def assert_addresses_public(addresses: Iterable[str]) -> None:
    for address in addresses:
        if _is_blocked_ip(address):
            raise SecurityError("Target resolves to a non-public address and is blocked.")


def origin_of(url: str) -> str:
    parts = urlsplit(url)
    return f"{parts.scheme}://{parts.netloc}"


def same_origin(url: str, other: str) -> bool:
    a, b = urlsplit(url), urlsplit(other)
    return (a.scheme.lower(), a.netloc.lower()) == (b.scheme.lower(), b.netloc.lower())
