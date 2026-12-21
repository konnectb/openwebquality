"""Security tests: URL validation, SSRF blocks, redirects, limits and rate limiting."""

from __future__ import annotations

import httpx
import pytest

from openwebquality.crawler import FetchError, HttpClient, RateLimiter
from openwebquality.security import SecurityError, normalize_url, validate_url


def public_resolver(host: str, port: int) -> list[str]:
    return ["93.184.216.34"]


@pytest.mark.parametrize(
    "url",
    [
        "file:///etc/passwd",
        "ftp://example.com/file",
        "javascript:alert(1)",
        "http://user:pass@example.com/",
        "http://example.com:8080/",
        "http://localhost/",
        "http://127.0.0.1/",
        "http://[::1]/",
        "http://10.0.0.5/",
        "http://192.168.1.10/",
        "http://169.254.169.254/latest/meta-data/",
        "http://172.16.0.1/",
        "http://100.64.0.1/",
        "http://0.0.0.0/",
        "http://service.local/",
        "not a url",
    ],
)
def test_validate_url_blocks_unsafe_targets(url: str) -> None:
    with pytest.raises(SecurityError):
        validate_url(url, resolver=public_resolver)


def test_validate_url_allows_public_target_and_normalizes() -> None:
    result = validate_url("HTTPS://Example.COM#frag", resolver=public_resolver)
    assert result == "https://example.com/"


def test_validate_url_blocks_hostname_resolving_to_private_ip() -> None:
    def private_resolver(host: str, port: int) -> list[str]:
        return ["93.184.216.34", "10.1.2.3"]

    with pytest.raises(SecurityError, match="private"):
        validate_url("https://rebind.example/", resolver=private_resolver)


def test_validate_url_blocks_unresolvable_host() -> None:
    def failing(host: str, port: int) -> list[str]:
        raise OSError("dns failure")

    with pytest.raises(SecurityError, match="resolve"):
        validate_url("https://missing.example/", resolver=failing)


def test_allow_private_explicitly_permits_loopback() -> None:
    assert validate_url("http://127.0.0.1:8080/path", allow_private=True) == "http://127.0.0.1:8080/path"


def test_normalize_strips_fragment_and_normalizes_path() -> None:
    assert normalize_url("https://Example.com/a?b=1#section") == "https://example.com/a?b=1"


def test_redirect_to_private_address_is_blocked() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(302, headers={"Location": "http://127.0.0.1/admin"})

    client = HttpClient(
        user_agent="test-agent",
        allow_private=False,
        delay=0,
        transport=httpx.MockTransport(handler),
        resolver=public_resolver,
    )
    try:
        with pytest.raises(SecurityError):
            client.get("https://public.example/")
    finally:
        client.close()


def test_too_many_redirects_raise_fetch_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(302, headers={"Location": str(request.url)})

    client = HttpClient(
        user_agent="test-agent",
        allow_private=False,
        delay=0,
        max_redirects=2,
        transport=httpx.MockTransport(handler),
        resolver=public_resolver,
    )
    try:
        with pytest.raises(FetchError, match="Too many redirects"):
            client.get("https://public.example/")
    finally:
        client.close()


def test_response_is_truncated_at_max_bytes() -> None:
    body = b"a" * 5000

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=body, headers={"Content-Type": "text/html; charset=utf-8"})

    client = HttpClient(
        user_agent="test-agent",
        allow_private=False,
        delay=0,
        max_bytes=100,
        transport=httpx.MockTransport(handler),
        resolver=public_resolver,
    )
    try:
        response = client.get("https://public.example/")
    finally:
        client.close()
    assert response.status_code == 200
    assert response.truncated is True
    assert len(response.text) == 100
    assert response.elapsed_ms >= 0


def test_fetch_error_surfaces_as_fetch_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused")

    client = HttpClient(
        user_agent="test-agent",
        allow_private=False,
        delay=0,
        transport=httpx.MockTransport(handler),
        resolver=public_resolver,
    )
    try:
        with pytest.raises(FetchError):
            client.get("https://public.example/")
    finally:
        client.close()


def test_rate_limiter_enforces_delay_between_requests() -> None:
    sleeps: list[float] = []
    limiter = RateLimiter(5.0, sleep=sleeps.append)
    limiter.wait()
    limiter.wait()
    assert len(sleeps) == 1
    assert 4.0 < sleeps[0] <= 5.0
    limiter_zero = RateLimiter(0, sleep=sleeps.append)
    limiter_zero.wait()
    limiter_zero.wait()
    assert len(sleeps) == 1
