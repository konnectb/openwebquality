"""Data models shared by the crawler, checks and report renderers."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from typing import Any

SCHEMA_VERSION = "1.0"

SEVERITIES = ("critical", "high", "medium", "low", "info")
SEVERITY_RANK = {name: index for index, name in enumerate(SEVERITIES)}

# Module order, display name and weight. Weights sum to 1.0.
MODULES: tuple[tuple[str, str, float], ...] = (
    ("technical_seo", "Technical SEO", 0.20),
    ("ai_readiness", "AI Search Readiness", 0.18),
    ("structured_data", "Structured Data", 0.10),
    ("social_meta", "Social / Meta", 0.12),
    ("accessibility", "Accessibility", 0.14),
    ("performance", "Performance", 0.16),
    ("security", "Basic Security", 0.10),
)
MODULE_NAMES = {key: name for key, name, _ in MODULES}
MODULE_WEIGHTS = {key: weight for key, _, weight in MODULES}


def utc_now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


@dataclass
class Instance:
    """One affected URL or piece of evidence for a rule."""

    url: str
    evidence: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {"url": self.url, "evidence": self.evidence}


@dataclass
class Finding:
    rule_id: str
    module: str
    severity: str
    title: str
    message: str
    how_to_fix: str
    instances: list[Instance] = field(default_factory=list)
    affected_count: int = 0
    references: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.severity not in SEVERITY_RANK:
            raise ValueError(f"Unknown severity: {self.severity}")
        if not self.affected_count:
            self.affected_count = len(self.instances)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["instances"] = [item.to_dict() for item in self.instances]
        return data


@dataclass
class ModuleResult:
    module: str
    name: str
    status: str  # completed | partial | not_run
    score: int | None
    checks_total: int
    checks_run: int
    summary: str
    findings: list[Finding] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    @property
    def coverage_percent(self) -> int:
        if not self.checks_total:
            return 0
        return round(100 * self.checks_run / self.checks_total)

    def severity_counts(self) -> dict[str, int]:
        counts = {name: 0 for name in SEVERITIES}
        for finding in self.findings:
            counts[finding.severity] += 1
        return counts

    def to_dict(self) -> dict[str, Any]:
        return {
            "module": self.module,
            "name": self.name,
            "status": self.status,
            "score": self.score,
            "coverage_percent": self.coverage_percent,
            "checks_total": self.checks_total,
            "checks_run": self.checks_run,
            "summary": self.summary,
            "severity_counts": self.severity_counts(),
            "findings": [finding.to_dict() for finding in self.findings],
            "notes": self.notes,
        }


@dataclass
class OverallResult:
    score: int | None
    grade: str
    coverage_percent: int
    is_partial: bool
    scored_modules: list[str]
    partial_modules: list[str]
    not_run_modules: list[str]
    note: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class AuditReport:
    tool_version: str
    generated_at: str
    target: str
    final_url: str
    pages: list[dict[str, Any]]
    modules: list[ModuleResult]
    overall: OverallResult
    options: dict[str, Any] = field(default_factory=dict)
    comparison: dict[str, Any] | None = None
    schema_version: str = SCHEMA_VERSION

    def all_findings(self) -> list[Finding]:
        items: list[Finding] = []
        for module in self.modules:
            items.extend(module.findings)
        return items

    def module(self, module_id: str) -> ModuleResult | None:
        for item in self.modules:
            if item.module == module_id:
                return item
        return None

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "tool_version": self.tool_version,
            "generated_at": self.generated_at,
            "target": self.target,
            "final_url": self.final_url,
            "pages": self.pages,
            "overall": self.overall.to_dict(),
            "modules": [module.to_dict() for module in self.modules],
            "comparison": self.comparison,
            "options": self.options,
        }


@dataclass
class RobotsRules:
    """Parsed robots.txt rules plus sitemap URLs."""

    groups: list[dict[str, Any]] = field(default_factory=list)
    sitemaps: list[str] = field(default_factory=list)

    def rules_for(self, user_agent: str) -> tuple[list[tuple[bool, str]], str | None]:
        """Return (rules, matched_agent) for a user agent.

        The most specific matching user-agent token wins. If no token matches,
        the wildcard group is used. Groups with the same selected token are merged.
        """
        ua = user_agent.lower()
        best_token: str | None = None
        for group in self.groups:
            for token in group["agents"]:
                token_lower = token.lower()
                matched = True if token_lower == "*" else token_lower in ua
                if not matched:
                    continue
                if token_lower == "*":
                    if best_token is None:
                        best_token = "*"
                elif best_token in (None, "*") or len(token_lower) > len(best_token):
                    best_token = token_lower
        if best_token is None:
            return [], None
        rules: list[tuple[bool, str]] = []
        for group in self.groups:
            tokens = [token.lower() for token in group["agents"]]
            if best_token in tokens:
                rules.extend(group["rules"])
        return rules, best_token

    def is_allowed(self, user_agent: str, path: str) -> bool:
        rules, matched = self.rules_for(user_agent)
        if matched is None or not rules:
            return True
        best_len = -1
        best_allow = True
        for allow, pattern in rules:
            if not pattern:
                # Empty Disallow means "allow everything"; empty Allow has no effect.
                if not allow and best_len < 0:
                    best_len = 0
                    best_allow = True
                continue
            if pattern_matches(pattern, path):
                length = len(pattern.replace("*", "").replace("$", ""))
                if length > best_len or (length == best_len and allow):
                    best_len = length
                    best_allow = allow
        return best_allow if best_len >= 0 else True

    def sitemap_list(self) -> list[str]:
        return list(self.sitemaps)


def pattern_matches(pattern: str, path: str) -> bool:
    """Match a robots.txt path pattern with * and optional trailing $."""
    import re

    anchored = pattern.endswith("$")
    body = pattern[:-1] if anchored else pattern
    regex = "^" + ".*".join(re.escape(part) for part in body.split("*"))
    if anchored:
        regex += "$"
    try:
        return re.match(regex, path) is not None
    except re.error:
        return False
