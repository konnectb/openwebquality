"""Shared helpers for check modules."""

from __future__ import annotations

import re
from typing import Any

from bs4 import BeautifulSoup

from ..crawler import MAX_INSTANCES, PageData
from ..models import Finding, Instance

SEVERITY_LABELS = {
    "critical": "Critical",
    "high": "High",
    "medium": "Medium",
    "low": "Low",
    "info": "Info",
}


class FindingCollector:
    """Aggregate repeated rule hits into one finding with evidence instances."""

    def __init__(self, module: str) -> None:
        self.module = module
        self._items: dict[str, Finding] = {}

    def add(
        self,
        rule_id: str,
        severity: str,
        title: str,
        message: str,
        how_to_fix: str,
        url: str,
        evidence: dict[str, Any] | None = None,
        *,
        references: list[str] | None = None,
        count: int = 1,
        instances: list[dict[str, Any]] | None = None,
    ) -> None:
        finding = self._items.get(rule_id)
        label = SEVERITY_LABELS.get(severity, severity)
        if finding is None:
            finding = Finding(
                rule_id=rule_id,
                module=self.module,
                severity=severity,
                title=f"{label}: {title}",
                message=message,
                how_to_fix=how_to_fix,
                instances=[],
                affected_count=0,
                references=list(references or []),
            )
            self._items[rule_id] = finding
        elif severity != finding.severity:
            # Each rule has one severity; guard against inconsistent callers.
            raise ValueError(f"Severity mismatch for rule {rule_id}")
        finding.affected_count += max(1, int(count or 1))
        if len(finding.instances) < MAX_INSTANCES:
            for item in instances or [{"url": url, "evidence": evidence or {}}]:
                if len(finding.instances) >= MAX_INSTANCES:
                    break
                finding.instances.append(Instance(url=item.get("url", url), evidence=item.get("evidence", {})))
        if references and not finding.references:
            finding.references = list(references)

    def findings(self) -> list[Finding]:
        return list(self._items.values())


def is_html_page(page: PageData) -> bool:
    if page.error or not page.body:
        return False
    content_type = page.content_type
    if "html" in content_type or "xhtml" in content_type:
        return True
    if not content_type:
        head = page.body.lstrip()[:200].lower()
        return head.startswith("<!doctype html") or head.startswith("<html")
    return False


def html_pages(pages: list[PageData]) -> list[PageData]:
    return [page for page in pages if is_html_page(page)]


def make_soup(page: PageData) -> BeautifulSoup:
    return BeautifulSoup(page.body, "html.parser")


def visible_text(soup: BeautifulSoup) -> str:
    clone = BeautifulSoup(str(soup), "html.parser")
    for tag in clone(["script", "style", "noscript", "template", "svg", "iframe"]):
        tag.decompose()
    text = clone.get_text(" ", strip=True)
    return re.sub(r"\s+", " ", text).strip()


def normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def excerpt(text: str, limit: int = 180) -> str:
    value = normalize_text(text)
    if len(value) <= limit:
        return value
    return value[: limit - 1].rstrip() + "…"


def header(page: PageData, name: str) -> str | None:
    return page.header(name)


def header_all(page: PageData, name: str) -> list[str]:
    return page.header_all(name)
