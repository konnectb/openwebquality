"""Performance checks using local Lighthouse mobile audit runs."""

from __future__ import annotations

from statistics import median
from typing import Any

from ..config import AuditOptions
from ..crawler import CrawlResult
from ..models import ModuleResult
from ..scoring import finalize_module
from .common import FindingCollector


def _metric_median(runs: list[dict[str, Any]], key: str) -> float | None:
    values: list[float] = []
    for run in runs:
        audits = run.get("audits") or {}
        item = audits.get(key) if isinstance(audits, dict) else None
        value = item.get("numericValue") if isinstance(item, dict) else None
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            values.append(float(value))
    return median(values) if values else None


def run(crawl: CrawlResult, options: AuditOptions) -> ModuleResult:
    lighthouse = crawl.lighthouse or {}
    requested_runs = max(1, int(lighthouse.get("requested_runs") or options.lighthouse_runs or 1))
    if lighthouse.get("status") != "ok":
        return finalize_module(
            "performance", [], checks_total=requested_runs, checks_run=0,
            notes=[f"Lighthouse audit: NOT_RUN — {lighthouse.get('reason') or 'tool unavailable.'}"],
        )

    # New shape: one entry per successful run. Fallback to the legacy single-run
    # shape keeps third-party fixtures and older JSON snapshots working.
    runs = [
        run_item for run_item in (lighthouse.get("runs") or [])
        if isinstance(run_item, dict)
        and isinstance(run_item.get("performance_score"), (int, float))
        and not isinstance(run_item.get("performance_score"), bool)
    ]
    if not runs and lighthouse.get("performance_score") is not None:
        runs = [{
            "final_url": lighthouse.get("final_url"),
            "performance_score": lighthouse.get("performance_score"),
            "audits": lighthouse.get("audits") or {},
        }]
        if not lighthouse.get("requested_runs"):
            requested_runs = 1

    if not runs:
        return finalize_module(
            "performance", [], checks_total=requested_runs, checks_run=0,
            notes=["Lighthouse audit: NOT_RUN — Lighthouse returned no performance score."],
        )

    checks_run = len(runs)
    scores = [int(round(float(run_item["performance_score"]))) for run_item in runs]
    score = int(round(median(scores)))
    median_runs = checks_run > 1 or requested_runs > 1
    collector = FindingCollector("performance")
    url = crawl.final_url
    runs_evidence = {"runs_used": checks_run, "lighthouse_scores": scores}

    if score < 50:
        collector.add(
            "perf_score_low", "high", "Lighthouse performance score is very low",
            "Mobile users are likely to experience slow loading or interaction.",
            "Profile the main page in Lighthouse, remove unused JavaScript, optimize images and reduce "
            "third-party scripts.",
            url, {"performance_score": score, "form_factor": "mobile", **runs_evidence},
        )
    elif score < 90:
        collector.add(
            "perf_score_low", "medium", "Lighthouse performance score needs work",
            "Mobile performance is below the recommended 90+ target.",
            "Review the Lighthouse opportunities (images, JavaScript, fonts, caching) and re-test.",
            url, {"performance_score": score, "form_factor": "mobile", **runs_evidence},
        )

    lcp = _metric_median(runs, "lcp")
    if lcp is not None:
        if lcp > 4000:
            collector.add(
                "perf_lcp_slow", "high", "Largest Contentful Paint is slow",
                "The main content takes more than 4 seconds to render on mobile lab conditions.",
                "Prioritize the LCP image or heading, preload critical assets and reduce server latency.",
                url, {"lcp_ms": round(lcp), "lcp_seconds": round(lcp / 1000, 2), **runs_evidence},
            )
        elif lcp > 2500:
            collector.add(
                "perf_lcp_slow", "medium", "Largest Contentful Paint needs improvement",
                "LCP is above the 2.5 second recommended threshold in lab conditions.",
                "Optimize the largest above-the-fold element, images and render-blocking resources.",
                url, {"lcp_ms": round(lcp), "lcp_seconds": round(lcp / 1000, 2), **runs_evidence},
            )

    cls = _metric_median(runs, "cls")
    if cls is not None and cls > 0.1:
        collector.add(
            "perf_cls_high", "high" if cls > 0.25 else "medium", "Cumulative Layout Shift is high",
            "Visible elements move while the page loads, which hurts usability.",
            "Reserve space for images, ads and embeds; avoid injecting content above existing content.",
            url, {"cls": round(cls, 3), **runs_evidence},
        )

    tbt = _metric_median(runs, "tbt")
    if tbt is not None and tbt > 200:
        collector.add(
            "perf_tbt_high", "medium" if tbt > 600 else "low", "Total Blocking Time is elevated",
            "Long tasks block the main thread and delay interaction.",
            "Split long JavaScript tasks, defer non-critical scripts and remove unused code.",
            url, {"tbt_ms": round(tbt), **runs_evidence},
        )

    weight = _metric_median(runs, "weight")
    if weight is not None and weight > 2_000_000:
        collector.add(
            "perf_page_weight_high", "low", "Page weight is above 2 MB",
            "Large pages cost more data and time, especially on mobile networks.",
            "Compress and resize images, lazy-load below-the-fold media and review third-party scripts.",
            url, {"bytes": round(weight), "megabytes": round(weight / 1_000_000, 2), **runs_evidence},
        )

    notes = ["Lighthouse mobile audit on the main page only; lab data, not real-user field data."]
    if median_runs:
        score_list = ", ".join(str(item) for item in scores)
        notes.append(
            f"Median of {checks_run} successful Lighthouse run(s) (requested: {requested_runs}; "
            f"scores: {score_list}). The median reduces but does not remove lab variation."
        )
    else:
        notes.append(
            "Single Lighthouse run: lab scores can vary between runs due to network and host load. "
            "Use --lighthouse-runs 3 (or 5) for a median, or disable performance and track field data separately."
        )
    errors = lighthouse.get("errors") or []
    if checks_run < requested_runs:
        detail = "; ".join(str(item) for item in errors)[:400]
        notes.append(
            f"Lighthouse runs NOT_RUN: {requested_runs - checks_run} of {requested_runs} run(s) failed"
            + (f" — {detail}" if detail else ".")
        )

    count = len({finding.rule_id for finding in collector.findings()})
    finding_word = "finding" if count == 1 else "findings"
    if checks_run >= requested_runs:
        if median_runs:
            summary = (
                f"Completed ({checks_run}/{requested_runs} checks): median Lighthouse mobile performance "
                f"score {score}/100 across {checks_run} runs, {count} {finding_word}."
            )
        else:
            summary = (
                f"Completed (1/1 checks): Lighthouse mobile performance score {score}/100, "
                f"{count} {finding_word}."
            )
    else:
        summary = (
            f"Partial coverage ({checks_run}/{requested_runs} checks): median Lighthouse mobile performance "
            f"score {score}/100 across {checks_run} successful runs, {count} {finding_word}."
        )
    return finalize_module(
        "performance", collector.findings(), checks_total=requested_runs, checks_run=checks_run,
        notes=notes, score_override=score, summary_override=summary,
    )
