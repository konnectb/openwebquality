"""Read-only crawler with SSRF protection, rate limits and optional tool probes."""

from __future__ import annotations

import hashlib
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urljoin, urlsplit

import httpx
from bs4 import BeautifulSoup

from . import tools
from .config import AI_BOTS, ASSET_EXTENSIONS, AuditOptions
from .models import RobotsRules
from .robots import parse_robots, path_of
from .security import Resolver, SecurityError, normalize_url, origin_of, same_origin, validate_url

MAX_INSTANCES = 6


class CrawlError(RuntimeError):
    """Raised when the audit cannot start or the target page cannot be fetched."""


class FetchError(RuntimeError):
    """Raised when a request fails after URL validation."""


@dataclass
class FetchResponse:
    url: str
    final_url: str
    status_code: int
    headers: dict[str, list[str]]
    text: str
    truncated: bool = False
    elapsed_ms: int = 0
    redirects: list[str] = field(default_factory=list)
    byte_count: int = 0

    def header(self, name: str) -> str | None:
        values = self.headers.get(name.lower())
        return values[0] if values else None

    def header_all(self, name: str) -> list[str]:
        return list(self.headers.get(name.lower(), []))


@dataclass
class PageData:
    requested_url: str
    final_url: str
    status_code: int
    headers: dict[str, list[str]]
    body: str
    elapsed_ms: int = 0
    redirects: list[str] = field(default_factory=list)
    truncated: bool = False
    error: str | None = None

    def header(self, name: str) -> str | None:
        values = self.headers.get(name.lower())
        return values[0] if values else None

    def header_all(self, name: str) -> list[str]:
        return list(self.headers.get(name.lower(), []))

    @property
    def content_type(self) -> str:
        return (self.header("content-type") or "").lower()

    @property
    def content_sha256(self) -> str:
        return hashlib.sha256(self.body.encode("utf-8", errors="replace")).hexdigest()

    def public_dict(self) -> dict[str, Any]:
        return {
            "url": self.requested_url,
            "final_url": self.final_url,
            "status_code": self.status_code,
            "content_type": self.header("content-type"),
            "bytes": len(self.body.encode("utf-8", errors="replace")),
            "content_sha256": self.content_sha256,
            "elapsed_ms": self.elapsed_ms,
            "truncated": self.truncated,
            "redirects": self.redirects,
            "error": self.error,
        }


@dataclass
class CrawlResult:
    target: str
    final_url: str
    origin: str
    pages: list[PageData]
    robots: RobotsRules | None
    robots_status: int | None
    robots_url: str
    robots_error: str | None = None
    llms: dict[str, Any] = field(default_factory=dict)
    sitemap: dict[str, Any] = field(default_factory=dict)
    bot_probes: dict[str, dict[str, Any]] = field(default_factory=dict)
    internal_links: dict[str, Any] = field(default_factory=dict)
    social_image: dict[str, Any] = field(default_factory=dict)
    rendered: dict[str, Any] = field(default_factory=lambda: {"status": "not_run", "reason": "Not run."})
    axe: dict[str, Any] = field(default_factory=lambda: {"status": "not_run", "reason": "Not run."})
    lighthouse: dict[str, Any] = field(default_factory=lambda: {"status": "not_run", "reason": "Not run."})

    @property
    def main_page(self) -> PageData:
        return self.pages[0]


class RateLimiter:
    """Minimum delay between requests to the same audit target."""

    def __init__(self, delay: float, sleep: Callable[[float], None] = time.sleep) -> None:
        self.delay = max(0.0, delay)
        self._sleep = sleep
        self._last = 0.0

    def wait(self) -> None:
        if self.delay <= 0:
            return
        now = time.monotonic()
        remaining = self.delay - (now - self._last)
        if remaining > 0:
            self._sleep(remaining)
        self._last = time.monotonic()


class HttpClient:
    """HTTP client that validates every URL and redirect hop before requesting."""

    def __init__(
        self,
        *,
        timeout: float = 15.0,
        delay: float = 0.5,
        allow_private: bool = False,
        max_bytes: int = 2_000_000,
        max_redirects: int = 5,
        user_agent: str,
        transport: httpx.BaseTransport | None = None,
        resolver: Resolver | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.allow_private = allow_private
        self.max_bytes = max_bytes
        self.max_redirects = max_redirects
        self.user_agent = user_agent
        self._resolver = resolver
        self._resolve_cache: dict[str, list[str]] = {}
        self.limiter = RateLimiter(delay, sleep=sleep)
        self._client = httpx.Client(
            follow_redirects=False,
            timeout=httpx.Timeout(timeout),
            transport=transport,
            headers={
                "User-Agent": user_agent,
                "Accept": "text/html,application/xhtml+xml,text/plain;q=0.9,*/*;q=0.5",
                "Accept-Language": "en-US,en;q=0.9",
            },
        )

    def validate(self, url: str) -> str:
        return validate_url(
            url,
            allow_private=self.allow_private,
            resolver=self._resolver,
            resolve_cache=self._resolve_cache,
        )

    def get(self, url: str, *, user_agent: str | None = None, max_bytes: int | None = None) -> FetchResponse:
        current = self.validate(url)
        limit = self.max_bytes if max_bytes is None else min(max_bytes, self.max_bytes)
        redirects: list[str] = []
        start = time.monotonic()
        for _hop in range(self.max_redirects + 1):
            self.limiter.wait()
            headers = {"User-Agent": user_agent} if user_agent else None
            try:
                with self._client.stream("GET", current, headers=headers) as response:
                    if response.status_code in (301, 302, 303, 307, 308) and "location" in response.headers:
                        next_url = urljoin(current, response.headers["location"])
                        self.validate(next_url)
                        redirects.append(current)
                        current = next_url
                        continue
                    charset = response.charset_encoding or "utf-8"
                    chunks: list[bytes] = []
                    total = 0
                    truncated = False
                    for chunk in response.iter_bytes():
                        remaining = limit - total
                        if remaining <= 0:
                            truncated = True
                            break
                        if len(chunk) > remaining:
                            chunks.append(chunk[:remaining])
                            total += remaining
                            truncated = True
                            break
                        chunks.append(chunk)
                        total += len(chunk)
                    raw = b"".join(chunks)
                    try:
                        text = raw.decode(charset, errors="replace")
                    except LookupError:
                        text = raw.decode("utf-8", errors="replace")
                    collected: dict[str, list[str]] = {}
                    for key, value in response.headers.multi_items():
                        collected.setdefault(key.lower(), []).append(value)
                    return FetchResponse(
                        url=url,
                        final_url=current,
                        status_code=response.status_code,
                        headers=collected,
                        text=text,
                        truncated=truncated,
                        elapsed_ms=int((time.monotonic() - start) * 1000),
                        redirects=redirects,
                        byte_count=len(raw),
                    )
            except SecurityError:
                raise
            except httpx.HTTPError as exc:
                raise FetchError(f"{type(exc).__name__}: {exc}") from exc
        raise FetchError("Too many redirects (limit reached).")

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> HttpClient:
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()


def _content_kind(response: FetchResponse) -> str:
    content_type = response.header("content-type") or ""
    return content_type.lower()


def _fetch_robots(client: HttpClient, target: str) -> dict[str, Any]:
    origin = origin_of(target)
    robots_url = f"{origin}/robots.txt"
    try:
        response = client.get(robots_url, max_bytes=500_000)
    except (FetchError, SecurityError) as exc:
        return {"url": robots_url, "status": None, "rules": None, "error": str(exc)}
    rules = parse_robots(response.text) if response.status_code == 200 else None
    return {"url": robots_url, "status": response.status_code, "rules": rules, "error": None}


def _pick_links(page: PageData, base_url: str, client: HttpClient) -> list[str]:
    links: list[str] = []
    seen: set[str] = set()
    try:
        soup = BeautifulSoup(page.body, "html.parser")
    except Exception:
        return links
    for anchor in soup.find_all("a", href=True):
        href = str(anchor["href"]).strip()
        if not href or href.startswith(("#", "mailto:", "tel:", "javascript:", "data:")):
            continue
        candidate = urljoin(base_url, href)
        candidate = candidate.split("#", 1)[0]
        try:
            normalized = normalize_url(candidate)
        except SecurityError:
            continue
        parts = urlsplit(normalized)
        if parts.scheme not in ("http", "https"):
            continue
        if not same_origin(base_url, normalized):
            continue
        path_lower = parts.path.lower()
        if any(path_lower.endswith(ext) for ext in ASSET_EXTENSIONS):
            continue
        if normalized in seen:
            continue
        try:
            client.validate(normalized)
        except SecurityError:
            continue
        seen.add(normalized)
        links.append(normalized)
    return links


def _run_lighthouse(client: HttpClient, url: str, options: AuditOptions, node_bin: str) -> dict[str, Any]:
    result = tools.run_lighthouse(url, options, node_bin=node_bin)
    if result.get("status") == "ok":
        runs = result.get("runs") or []
        final_urls = [run.get("final_url") or url for run in runs] or [result.get("final_url") or url]
        for final_url in final_urls:
            try:
                client.validate(final_url)
            except SecurityError as exc:
                return {"status": "not_run", "reason": f"Lighthouse final URL blocked by SSRF policy: {exc}"}
    return result


def _og_image_url(page: PageData) -> str:
    """Return the main page og:image URL, matching attribute names case-insensitively."""
    try:
        soup = BeautifulSoup(page.body, "html.parser")
    except Exception:
        return ""
    for meta in soup.find_all("meta"):
        attrs = {str(key).lower(): value for key, value in (meta.attrs or {}).items()}
        key = str(attrs.get("property") or attrs.get("name") or "").strip().lower()
        if key == "og:image":
            content = str(attrs.get("content") or "").strip()
            if content:
                return urljoin(page.final_url, content)
    return ""


def crawl(target: str, options: AuditOptions, *, transport: httpx.BaseTransport | None = None,
          resolver: Resolver | None = None, sleep: Callable[[float], None] = time.sleep) -> CrawlResult:
    """Fetch the target, discover same-origin links and run bounded extra probes.

    All URLs are validated before each request. Only GET requests are made.
    """
    owns_client = True
    client = HttpClient(
        timeout=options.timeout,
        delay=options.delay,
        allow_private=options.allow_private,
        user_agent=options.user_agent,
        transport=transport,
        resolver=resolver,
        sleep=sleep,
    )
    try:
        try:
            normalized = client.validate(target)
        except SecurityError as exc:
            raise CrawlError(f"Target URL rejected: {exc}") from exc
        origin = origin_of(normalized)

        robots_info = _fetch_robots(client, normalized)
        robots: RobotsRules | None = robots_info["rules"]
        robots_status: int | None = robots_info["status"]
        robots_error: str | None = robots_info["error"]
        main_path = path_of(normalized)
        if (
            robots is not None
            and not options.owner_authorized
            and not robots.is_allowed(options.user_agent, main_path)
        ):
            raise CrawlError(
                "Target is disallowed by robots.txt for this user agent. "
                "Use --owner-authorized only if you own or are authorized to audit this site."
            )

        queue: deque[str] = deque([normalized])
        queued: set[str] = {normalized}
        pages: list[PageData] = []
        all_links: set[str] = set()
        skipped_by_robots: set[str] = set()

        while queue and len(pages) < options.max_pages:
            url = queue.popleft()
            try:
                response = client.get(url)
                page = PageData(
                    requested_url=url,
                    final_url=response.final_url,
                    status_code=response.status_code,
                    headers=response.headers,
                    body=response.text,
                    elapsed_ms=response.elapsed_ms,
                    redirects=response.redirects,
                    truncated=response.truncated,
                )
            except SecurityError as exc:
                if url == normalized:
                    raise CrawlError(f"Target URL rejected: {exc}") from exc
                continue
            except FetchError as exc:
                page = PageData(
                    requested_url=url,
                    final_url=url,
                    status_code=0,
                    headers={},
                    body="",
                    error=str(exc),
                )
                pages.append(page)
                if url == normalized:
                    raise CrawlError(f"Could not fetch target {url}: {exc}") from exc
                continue
            pages.append(page)

            if 200 <= page.status_code < 300 and "html" in page.content_type:
                for link in _pick_links(page, page.final_url, client):
                    all_links.add(link)
                    if link in queued:
                        continue
                    if (
                        robots is not None
                        and not options.owner_authorized
                        and not robots.is_allowed(options.user_agent, path_of(link))
                    ):
                        skipped_by_robots.add(link)
                        continue
                    if len(queued) >= options.max_pages:
                        continue
                    queued.add(link)
                    queue.append(link)

        main = pages[0]
        result = CrawlResult(
            target=normalized,
            final_url=main.final_url,
            origin=origin,
            pages=pages,
            robots=robots,
            robots_status=robots_status,
            robots_url=robots_info["url"],
            robots_error=robots_error,
        )

        main_ok = 200 <= main.status_code < 400 and not main.error
        # llms.txt and sitemap probes.
        if main_ok:
            llms_url = f"{origin}/llms.txt"
            try:
                llms_response = client.get(llms_url, max_bytes=200_000)
                kind = _content_kind(llms_response)
                soft_404 = llms_response.status_code == 200 and "html" in kind
                result.llms = {
                    "url": llms_url,
                    "status": 404 if soft_404 else llms_response.status_code,
                    "soft_404": soft_404,
                    "bytes": len(llms_response.text.encode("utf-8")),
                    "error": None,
                }
            except (FetchError, SecurityError) as exc:
                result.llms = {"url": llms_url, "status": None, "error": str(exc)}
        else:
            result.llms = {"url": f"{origin}/llms.txt", "status": None,
                           "error": f"Main page returned HTTP {main.status_code}."}

        sitemap_url = None
        source = "default"
        if robots is not None and robots.sitemaps:
            sitemap_url = robots.sitemaps[0]
            source = "robots"
        else:
            sitemap_url = f"{origin}/sitemap.xml"
        if main_ok:
            try:
                sitemap_response = client.get(sitemap_url, max_bytes=500_000)
                result.sitemap = {
                    "url": sitemap_response.final_url,
                    "source": source,
                    "status": sitemap_response.status_code,
                    "in_robots": source == "robots",
                    "error": None,
                }
            except (FetchError, SecurityError) as exc:
                result.sitemap = {"url": sitemap_url, "source": source, "status": None,
                                  "in_robots": source == "robots", "error": str(exc)}
        else:
            result.sitemap = {"url": sitemap_url, "source": source, "status": None,
                              "in_robots": source == "robots",
                              "error": f"Main page returned HTTP {main.status_code}."}

        # Bot access probes (read-only, homepage only).
        if main_ok:
            bot_path = path_of(main.final_url)
            for bot_name, bot_ua in AI_BOTS.items():
                allowed = robots.is_allowed(bot_ua, bot_path) if robots is not None else True
                entry: dict[str, Any] = {
                    "url": main.final_url,
                    "path": bot_path,
                    "robots_allowed": allowed,
                    "status": None,
                    "error": None,
                }
                if allowed:
                    try:
                        probe = client.get(main.final_url, user_agent=bot_ua, max_bytes=65_536)
                        attempts = 1
                        # One polite retry for clearly transient responses reduces false positives.
                        if probe.status_code in (429, 502, 503, 504):
                            time.sleep(1.0)
                            probe = client.get(main.final_url, user_agent=bot_ua, max_bytes=65_536)
                            attempts = 2
                        entry["status"] = probe.status_code
                        entry["attempts"] = attempts
                    except (FetchError, SecurityError) as exc:
                        entry["error"] = str(exc)
                result.bot_probes[bot_name] = entry
        else:
            for bot_name in AI_BOTS:
                result.bot_probes[bot_name] = {
                    "url": main.final_url,
                    "path": path_of(main.final_url),
                    "robots_allowed": None,
                    "status": None,
                    "error": f"Main page returned HTTP {main.status_code}.",
                }

        # Internal link check (bounded).
        crawled = {page.final_url for page in pages} | {page.requested_url for page in pages}
        candidates = sorted(link for link in all_links if link not in crawled and link not in skipped_by_robots)
        checked = 0
        broken: list[dict[str, Any]] = []
        if main_ok:
            limit = min(options.check_links, len(candidates))
            for link in candidates[:limit]:
                checked += 1
                try:
                    response = client.get(link, max_bytes=20_000)
                    if response.status_code >= 400:
                        broken.append({"url": link, "status": response.status_code, "error": None})
                except SecurityError as exc:
                    broken.append({"url": link, "status": None, "error": f"blocked: {exc}"})
                except FetchError as exc:
                    broken.append({"url": link, "status": None, "error": str(exc)})
        result.internal_links = {
            "total": len(candidates),
            "checked": checked,
            "broken": broken[:MAX_INSTANCES],
            "broken_count": len(broken),
            "truncated": len(candidates) > checked,
            "skipped_by_robots": len(skipped_by_robots),
            "available": main_ok,
        }

        # Social share image probe (main page og:image only, bounded GET).
        og_image = _og_image_url(main) if main_ok else ""
        if not main_ok:
            result.social_image = {
                "url": None, "status": None, "content_type": None, "bytes": None,
                "truncated": False, "error": f"Main page returned HTTP {main.status_code}.",
            }
        elif not og_image:
            result.social_image = {
                "url": None, "status": None, "content_type": None, "bytes": None,
                "truncated": False, "error": None,
            }
        elif (
            robots is not None
            and not options.owner_authorized
            and same_origin(main.final_url, og_image)
            and not robots.is_allowed(options.user_agent, path_of(og_image))
        ):
            result.social_image = {
                "url": og_image, "status": None, "content_type": None, "bytes": None,
                "truncated": False,
                "error": "og:image path is disallowed by robots.txt for this user agent.",
            }
        else:
            try:
                image_response = client.get(og_image, max_bytes=2_000_000)
                result.social_image = {
                    "url": image_response.final_url,
                    "status": image_response.status_code,
                    "content_type": image_response.header("content-type"),
                    "bytes": image_response.byte_count,
                    "truncated": image_response.truncated,
                    "error": None,
                }
            except (FetchError, SecurityError) as exc:
                result.social_image = {
                    "url": og_image, "status": None, "content_type": None, "bytes": None,
                    "truncated": False, "error": str(exc),
                }

        # Optional tools. Disabled when the main page failed.
        if main_ok:
            if options.render == "off":
                result.rendered = {"status": "not_run", "reason": "Disabled by --render off."}
                result.axe = {"status": "not_run", "reason": "Disabled by --render off."}
            else:
                result.rendered = tools.run_render(main.final_url, options, node_bin=options.node_bin)
                if result.rendered.get("status") == "ok":
                    try:
                        client.validate(result.rendered.get("final_url") or main.final_url)
                    except SecurityError as exc:
                        result.rendered = {"status": "not_run", "reason": f"Rendered URL blocked by SSRF policy: {exc}"}
                    else:
                        # Keep compact output for JSON.
                        text = result.rendered.pop("text", "") or ""
                        html = result.rendered.pop("html", "") or ""
                        result.rendered["text"] = text
                        result.rendered["text_length"] = len(text)
                        result.rendered["html_length"] = len(html)
                if options.render == "off":
                    result.axe = {"status": "not_run", "reason": "Disabled by --render off."}
                else:
                    result.axe = tools.run_axe(main.final_url, options, node_bin=options.node_bin)
                if result.axe.get("status") == "ok":
                    try:
                        client.validate(result.axe.get("final_url") or main.final_url)
                    except SecurityError as exc:
                        result.axe = {"status": "not_run", "reason": f"Axe URL blocked by SSRF policy: {exc}"}
            if options.lighthouse == "off":
                result.lighthouse = {"status": "not_run", "reason": "Disabled by --lighthouse off."}
            else:
                result.lighthouse = _run_lighthouse(client, main.final_url, options, options.node_bin)
        else:
            reason = f"Main page returned HTTP {main.status_code}."
            result.rendered = {"status": "not_run", "reason": reason}
            result.axe = {"status": "not_run", "reason": reason}
            result.lighthouse = {"status": "not_run", "reason": reason}

        return result
    finally:
        if owns_client:
            client.close()
