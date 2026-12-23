"""Shared pytest fixtures and builders (no external network)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from openwebquality.config import AI_BOTS, AuditOptions
from openwebquality.crawler import CrawlResult, PageData
from openwebquality.models import RobotsRules
from openwebquality.robots import parse_robots

FIXTURES = Path(__file__).parent / "fixtures"

GOOD_HEADERS = {
    "content-type": "text/html; charset=utf-8",
    "strict-transport-security": "max-age=31536000; includeSubDomains",
    "content-security-policy": "default-src 'self'; frame-ancestors 'none'; base-uri 'self'",
    "x-content-type-options": "nosniff",
    "referrer-policy": "strict-origin-when-cross-origin",
    "permissions-policy": "camera=(), microphone=(), geolocation=()",
    "x-frame-options": "DENY",
    "set-cookie": "session_id=abc; Secure; HttpOnly; SameSite=Lax",
}


@pytest.fixture
def good_html() -> str:
    return (FIXTURES / "good.html").read_text(encoding="utf-8")


@pytest.fixture
def issues_html() -> str:
    return (FIXTURES / "issues.html").read_text(encoding="utf-8")


@pytest.fixture
def default_options() -> AuditOptions:
    return AuditOptions(delay=0, render="off", lighthouse="off", allow_private=True)


def make_page(
    html: str,
    *,
    url: str = "https://example.com/",
    final_url: str | None = None,
    status_code: int = 200,
    headers: dict[str, Any] | None = None,
    content_type: str | None = "text/html; charset=utf-8",
    error: str | None = None,
) -> PageData:
    merged = dict(headers or GOOD_HEADERS)
    if content_type is not None and "content-type" not in {key.lower() for key in merged}:
        merged["content-type"] = content_type
    normalized: dict[str, list[str]] = {}
    for key, value in merged.items():
        normalized[key.lower()] = list(value) if isinstance(value, (list, tuple)) else [str(value)]
    return PageData(
        requested_url=url,
        final_url=final_url or url,
        status_code=status_code,
        headers=normalized,
        body=html,
        error=error,
    )


def default_bot_probes(url: str = "https://example.com/", status: int = 200, **overrides: Any) -> dict[str, Any]:
    probes: dict[str, Any] = {}
    for name in AI_BOTS:
        probes[name] = {
            "url": url,
            "path": "/",
            "robots_allowed": True,
            "status": status,
            "error": None,
        }
    probes.update(overrides)
    return probes


def make_crawl(
    html: str | None = None,
    *,
    url: str = "https://example.com/",
    pages: list[PageData] | None = None,
    headers: dict[str, Any] | None = None,
    status_code: int = 200,
    robots_text: str | None = "User-agent: *\nAllow: /\n",
    robots_status: int | None = 200,
    robots_error: str | None = None,
    llms: dict[str, Any] | None = None,
    sitemap: dict[str, Any] | None = None,
    bot_probes: dict[str, Any] | None = None,
    internal_links: dict[str, Any] | None = None,
    rendered: dict[str, Any] | None = None,
    axe: dict[str, Any] | None = None,
    lighthouse: dict[str, Any] | None = None,
    social_image: dict[str, Any] | None = None,
) -> CrawlResult:
    if pages is None:
        if html is None:
            html = (FIXTURES / "good.html").read_text(encoding="utf-8")
        pages = [make_page(html, url=url, headers=headers, status_code=status_code)]
    robots: RobotsRules | None = None
    if robots_status == 200 and robots_text is not None:
        robots = parse_robots(robots_text)
    origin = url.rstrip("/")
    if llms is None:
        llms = {"url": url + "llms.txt", "status": 404, "soft_404": False, "error": None}
    if sitemap is None:
        sitemap = {"url": origin + "/sitemap.xml", "source": "default", "status": 200,
                   "in_robots": False, "error": None}
    if bot_probes is None:
        bot_probes = default_bot_probes(url)
    if internal_links is None:
        internal_links = {"total": 0, "checked": 0, "broken": [], "broken_count": 0,
                          "truncated": False, "skipped_by_robots": 0, "available": True}
    if rendered is None:
        rendered = {"status": "not_run", "reason": "Disabled in test."}
    if axe is None:
        axe = {"status": "not_run", "reason": "Disabled in test."}
    if lighthouse is None:
        lighthouse = {"status": "not_run", "reason": "Disabled in test."}
    if social_image is None:
        social_image = {
            "url": "https://example.com/assets/og-card.png",
            "status": 200,
            "content_type": "image/png",
            "bytes": 150_000,
            "truncated": False,
            "error": None,
        }
    return CrawlResult(
        target=url,
        final_url=pages[0].final_url,
        origin=url.rstrip("/"),
        pages=pages,
        robots=robots,
        robots_status=robots_status,
        robots_url=url.rstrip("/") + "/robots.txt",
        robots_error=robots_error,
        llms=llms,
        sitemap=sitemap,
        bot_probes=bot_probes,
        internal_links=internal_links,
        rendered=rendered,
        axe=axe,
        lighthouse=lighthouse,
        social_image=social_image,
    )
