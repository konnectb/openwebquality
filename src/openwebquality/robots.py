"""robots.txt parser with user-agent selection and Allow/Disallow precedence."""

from __future__ import annotations

import re
from urllib.parse import urlsplit

from .models import RobotsRules


def parse_robots(text: str) -> RobotsRules:
    """Parse robots.txt text into grouped rules and sitemap URLs.

    Supports User-agent, Allow, Disallow (including * and $ patterns), comments
    and Sitemap directives. Unknown directives are ignored.
    """
    groups: list[dict] = []
    sitemaps: list[str] = []
    current: dict | None = None
    last_was_agent = False

    for raw_line in text.lstrip("\ufeff").splitlines():
        line = raw_line.split("#", 1)[0].strip()
        if not line or ":" not in line:
            continue
        key, value = line.split(":", 1)
        key = key.strip().lower()
        value = value.strip()
        if key == "user-agent":
            if current is None or not last_was_agent:
                current = {"agents": [], "rules": []}
                groups.append(current)
            if value:
                current["agents"].append(value)
            last_was_agent = True
        elif key in ("allow", "disallow"):
            last_was_agent = False
            if current is None:
                current = {"agents": ["*"], "rules": []}
                groups.append(current)
            current["rules"].append((key == "allow", value))
        elif key == "sitemap":
            last_was_agent = False
            if value:
                sitemaps.append(value)
        else:
            last_was_agent = False

    # Drop groups without agents.
    groups = [group for group in groups if group["agents"]]
    return RobotsRules(groups=groups, sitemaps=sitemaps)


def robots_url_for(url: str, scheme: str, netloc: str) -> str:
    return f"{scheme}://{netloc}/robots.txt"


def path_of(url: str) -> str:
    parts = urlsplit(url)
    path = parts.path or "/"
    if parts.query:
        path = f"{path}?{parts.query}"
    return path


def path_matches(pattern: str, path: str) -> bool:
    if not pattern:
        return False
    anchored = pattern.endswith("$")
    body = pattern[:-1] if anchored else pattern
    regex = "^" + ".*".join(re.escape(part) for part in body.split("*"))
    if anchored:
        regex += "$"
    return re.match(regex, path) is not None
