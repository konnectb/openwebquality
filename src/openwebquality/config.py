"""Audit options and shared constants."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

DEFAULT_USER_AGENT = "OpenWebQuality/0.1.0 (read-only web quality audit bot)"

# User agents used only for read-only access checks. These are readiness probes,
# not measurements of citations or rankings in AI answers.
AI_BOTS: dict[str, str] = {
    "GPTBot": "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; GPTBot/1.2; +https://openai.com/gptbot",
    "OAI-SearchBot": (
        "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; OAI-SearchBot/1.0; "
        "+https://openai.com/searchbot"
    ),
    "ChatGPT-User": (
        "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; ChatGPT-User/1.0; "
        "+https://openai.com/bot"
    ),
    "ClaudeBot": "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; ClaudeBot/1.0; +claudebot@anthropic.com",
    "PerplexityBot": (
        "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; PerplexityBot/1.0; "
        "+https://perplexity.ai/perplexitybot)"
    ),
}

ASSET_EXTENSIONS = {
    ".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg", ".ico", ".bmp", ".avif",
    ".pdf", ".zip", ".rar", ".7z", ".gz", ".tar",
    ".mp3", ".wav", ".mp4", ".webm", ".mov", ".avi",
    ".css", ".js", ".mjs", ".json", ".xml", ".txt", ".map",
    ".woff", ".woff2", ".ttf", ".otf", ".eot",
    ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx",
}


@dataclass
class AuditOptions:
    max_pages: int = 1
    timeout: float = 15.0
    delay: float = 0.5
    allow_private: bool = False
    owner_authorized: bool = False
    render: str = "auto"  # auto | on | off
    lighthouse: str = "auto"  # auto | on | off
    lighthouse_runs: int = 1
    check_links: int = 10
    user_agent: str = DEFAULT_USER_AGENT
    node_bin: str = "node"
    # Owner-declared profile URLs by platform (facebook, instagram, ...).
    # Validated for shape/consistency only; profiles are never fetched.
    declared_profiles: dict[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not 1 <= self.max_pages <= 25:
            raise ValueError("max_pages must be between 1 and 25.")
        if not 0 <= self.check_links <= 50:
            raise ValueError("check_links must be between 0 and 50.")
        if self.render not in ("auto", "on", "off"):
            raise ValueError("render must be auto, on or off.")
        if self.lighthouse not in ("auto", "on", "off"):
            raise ValueError("lighthouse must be auto, on or off.")
        if not 1 <= self.lighthouse_runs <= 5:
            raise ValueError("lighthouse_runs must be between 1 and 5.")

    def public_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data.pop("node_bin", None)
        return data
