"""Audit orchestration: crawl, run modules, compute overall score and comparison."""

from __future__ import annotations

from typing import Any

from . import __version__
from .checks import MODULE_RUNNERS
from .config import AuditOptions
from .crawler import CrawlResult, crawl
from .models import AuditReport, utc_now
from .scoring import compare_to_baseline, compute_overall


def build_report(
    crawl_result: CrawlResult,
    options: AuditOptions,
    baseline: dict[str, Any] | None = None,
) -> AuditReport:
    modules = [runner.run(crawl_result, options) for runner in MODULE_RUNNERS]
    overall = compute_overall(modules)
    report = AuditReport(
        tool_version=__version__,
        generated_at=utc_now(),
        target=crawl_result.target,
        final_url=crawl_result.final_url,
        pages=[page.public_dict() for page in crawl_result.pages],
        modules=modules,
        overall=overall,
        options=options.public_dict(),
    )
    if baseline is not None:
        report.comparison = compare_to_baseline(report, baseline)
    return report


def run_audit(
    target: str,
    options: AuditOptions,
    baseline: dict[str, Any] | None = None,
) -> AuditReport:
    crawl_result = crawl(target, options)
    return build_report(crawl_result, options, baseline)
