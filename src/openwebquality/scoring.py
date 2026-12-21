"""Deterministic scoring, module finalization and report comparison."""

from __future__ import annotations

from typing import Any

from .models import (
    MODULE_NAMES,
    MODULE_WEIGHTS,
    SEVERITIES,
    SEVERITY_RANK,
    AuditReport,
    Finding,
    ModuleResult,
    OverallResult,
)

# Penalty per unique failing rule. ``info`` never reduces the score.
PENALTIES = {"critical": 30, "high": 18, "medium": 9, "low": 4, "info": 0}


def sort_findings(findings: list[Finding]) -> list[Finding]:
    return sorted(
        findings,
        key=lambda item: (SEVERITY_RANK.get(item.severity, 99), item.rule_id, item.title),
    )


def score_findings(findings: list[Finding]) -> int:
    """Score = 100 minus the penalty of each unique rule (worst severity wins)."""
    worst: dict[str, int] = {}
    for finding in findings:
        penalty = PENALTIES.get(finding.severity, 0)
        worst[finding.rule_id] = max(worst.get(finding.rule_id, 0), penalty)
    return max(0, 100 - sum(worst.values()))


def finalize_module(
    module: str,
    findings: list[Finding],
    *,
    checks_total: int,
    checks_run: int,
    notes: list[str] | None = None,
    score_override: int | None = None,
    summary_override: str | None = None,
) -> ModuleResult:
    """Build a ModuleResult that never awards points to a module that did not run.

    - No checks executed -> NOT_RUN, score None.
    - Some checks executed -> PARTIAL, score only reflects checks that ran.
    - All checks executed -> COMPLETED.
    Partial and not-run modules are excluded from the overall score.
    """
    notes = list(notes or [])
    findings = sort_findings(findings)
    if checks_total <= 0 or checks_run <= 0:
        status = "not_run"
        score: int | None = None
        checks_run = 0
        if not notes:
            notes.append("Module did not run; no score was awarded.")
    else:
        status = "completed" if checks_run >= checks_total else "partial"
        score = score_override if score_override is not None else score_findings(findings)
        score = max(0, min(100, int(round(score))))
    counts = {name: 0 for name in SEVERITIES}
    for finding in findings:
        counts[finding.severity] += 1
    if summary_override:
        summary = summary_override
    elif status == "not_run":
        summary = "Not run. No score awarded."
    else:
        parts = [f"{counts[name]} {name}" for name in SEVERITIES if counts[name]]
        detail = ", ".join(parts) if parts else "no findings"
        prefix = "Partial coverage" if status == "partial" else "Completed"
        summary = f"{prefix} ({checks_run}/{checks_total} checks): {detail}."
    return ModuleResult(
        module=module,
        name=MODULE_NAMES.get(module, module),
        status=status,
        score=score,
        checks_total=checks_total,
        checks_run=checks_run,
        summary=summary,
        findings=findings,
        notes=notes,
    )


def grade_for(score: int | None) -> str:
    if score is None:
        return "NOT RATED"
    if score >= 90:
        return "A"
    if score >= 80:
        return "B"
    if score >= 70:
        return "C"
    if score >= 60:
        return "D"
    return "F"


def compute_overall(modules: list[ModuleResult]) -> OverallResult:
    """Weighted average over COMPLETED modules only.

    Partial and not-run modules never add points and are listed explicitly.
    """
    total = len(modules)
    scored = [m for m in modules if m.status == "completed" and m.score is not None]
    partial = [m for m in modules if m.status == "partial"]
    not_run = [m for m in modules if m.status == "not_run"]
    if not scored:
        return OverallResult(
            score=None,
            grade="NOT RATED",
            coverage_percent=0,
            is_partial=True,
            scored_modules=[],
            partial_modules=[m.module for m in partial],
            not_run_modules=[m.module for m in not_run],
            note="No module completed. Overall score is not available.",
        )
    weight_sum = sum(MODULE_WEIGHTS[m.module] for m in scored)
    weighted = sum((m.score or 0) * MODULE_WEIGHTS[m.module] for m in scored)
    score = int(round(weighted / weight_sum)) if weight_sum else 0
    coverage = round(100 * len(scored) / total) if total else 0
    is_partial = len(scored) < total
    if is_partial:
        note = (
            f"Score based on {len(scored)} of {total} completed modules only. "
            "Partial and not-run modules are excluded from the score."
        )
    else:
        note = f"Score based on all {total} completed modules."
    return OverallResult(
        score=score,
        grade=grade_for(score),
        coverage_percent=coverage,
        is_partial=is_partial,
        scored_modules=[m.module for m in scored],
        partial_modules=[m.module for m in partial],
        not_run_modules=[m.module for m in not_run],
        note=note,
    )


def findings_at_or_above(findings: list[Finding], fail_on: str) -> list[Finding]:
    if fail_on == "none":
        return []
    threshold = SEVERITY_RANK.get(fail_on)
    if threshold is None:
        raise ValueError(f"Unknown fail-on threshold: {fail_on}")
    return [item for item in findings if SEVERITY_RANK[item.severity] <= threshold]


def _finding_index(report: dict[str, Any]) -> dict[str, dict[str, Any]]:
    index: dict[str, dict[str, Any]] = {}
    for module in report.get("modules", []):
        for finding in module.get("findings", []):
            key = f"{finding.get('module')}:{finding.get('rule_id')}"
            index[key] = {
                "rule_id": finding.get("rule_id"),
                "module": finding.get("module"),
                "severity": finding.get("severity"),
                "title": finding.get("title"),
            }
    return index


def compare_to_baseline(current: AuditReport, baseline: dict[str, Any]) -> dict[str, Any]:
    """Compare current report against a baseline report dictionary.

    Regressions are new rules or rules whose severity got worse. Resolved rules
    are rules present in the baseline and absent now.
    """
    current_index = _finding_index(current.to_dict())
    baseline_index = _finding_index(baseline)
    new_keys = sorted(set(current_index) - set(baseline_index))
    resolved_keys = sorted(set(baseline_index) - set(current_index))
    worsened: list[dict[str, Any]] = []
    improved: list[dict[str, Any]] = []
    for key in sorted(set(current_index) & set(baseline_index)):
        now = current_index[key]
        before = baseline_index[key]
        now_rank = SEVERITY_RANK.get(str(now["severity"]), 99)
        before_rank = SEVERITY_RANK.get(str(before["severity"]), 99)
        if now_rank < before_rank:
            worsened.append({"key": key, "rule_id": now["rule_id"], "module": now["module"],
                             "from": before["severity"], "to": now["severity"], "severity": now["severity"],
                             "title": now["title"]})
        elif now_rank > before_rank:
            improved.append({"key": key, "rule_id": now["rule_id"], "module": now["module"],
                             "from": before["severity"], "to": now["severity"], "severity": now["severity"],
                             "title": now["title"]})
    current_score = current.overall.score
    baseline_overall = baseline.get("overall", {})
    baseline_score = baseline_overall.get("score")
    score_delta = (
        current_score - baseline_score
        if current_score is not None and isinstance(baseline_score, (int, float))
        else None
    )
    return {
        "baseline_generated_at": baseline.get("generated_at"),
        "baseline_target": baseline.get("target"),
        "baseline_score": baseline_score,
        "current_score": current_score,
        "score_delta": score_delta,
        "new_findings": [current_index[key] for key in new_keys],
        "resolved_findings": [baseline_index[key] for key in resolved_keys],
        "worsened_findings": worsened,
        "improved_findings": improved,
    }


def comparison_regressions(comparison: dict[str, Any], fail_on: str) -> list[dict[str, Any]]:
    if fail_on == "none":
        return []
    threshold = SEVERITY_RANK[fail_on]
    regressions: list[dict[str, Any]] = []
    for item in comparison.get("new_findings", []):
        if SEVERITY_RANK.get(str(item.get("severity")), 99) <= threshold:
            regressions.append({**item, "change": "new"})
    for item in comparison.get("worsened_findings", []):
        if SEVERITY_RANK.get(str(item.get("to")), 99) <= threshold:
            regressions.append({**item, "change": "worsened", "severity": item.get("to")})
    return regressions
