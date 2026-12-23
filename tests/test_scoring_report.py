"""Scoring, NOT_RUN honesty, comparison and report rendering tests."""

from __future__ import annotations

import json
from datetime import UTC, datetime

from openwebquality.models import (
    AuditReport,
    Finding,
    Instance,
    ModuleResult,
    OverallResult,
    utc_now,
)
from openwebquality.report import render_html, render_json, render_markdown, render_sarif
from openwebquality.scoring import (
    compare_to_baseline,
    comparison_regressions,
    compute_overall,
    finalize_module,
    findings_at_or_above,
    score_findings,
)


def _finding(rule_id: str, severity: str, module: str = "technical_seo", evidence: dict | None = None) -> Finding:
    return Finding(
        rule_id=rule_id,
        module=module,
        severity=severity,
        title=f"{severity.title()}: {rule_id}",
        message="Message",
        how_to_fix="Fix it",
        instances=[Instance(url="https://example.com/", evidence=evidence or {})],
        affected_count=1,
    )


def _report(modules: list[ModuleResult], overall: OverallResult | None = None) -> AuditReport:
    return AuditReport(
        tool_version="0.1.0",
        generated_at="2026-12-18T00:00:00Z",
        target="https://example.com/",
        final_url="https://example.com/",
        pages=[{"final_url": "https://example.com/", "status_code": 200, "content_type": "text/html",
                "bytes": 1000, "elapsed_ms": 10, "redirects": [], "truncated": False, "error": None}],
        modules=modules,
        overall=overall or compute_overall(modules),
        options={"max_pages": 1, "delay": 0.5, "render": "auto", "lighthouse": "auto"},
    )


def test_not_run_module_has_no_score_and_no_positive_points():
    module = finalize_module("performance", [], checks_total=1, checks_run=0, notes=["unavailable"])
    assert module.status == "not_run"
    assert module.score is None
    assert module.coverage_percent == 0
    overall = compute_overall([module])
    assert overall.score is None
    assert overall.grade == "NOT RATED"
    assert overall.coverage_percent == 0
    assert overall.not_run_modules == ["performance"]


def test_partial_module_has_score_but_is_excluded_from_overall():
    partial = finalize_module(
        "ai_readiness", [_finding("ai_thin_content", "medium", "ai_readiness")],
        checks_total=5, checks_run=4, notes=["render NOT_RUN"],
    )
    assert partial.status == "partial"
    assert partial.score == 91
    completed = finalize_module("technical_seo", [], checks_total=10, checks_run=10)
    overall = compute_overall([completed, partial])
    assert overall.scored_modules == ["technical_seo"]
    assert overall.partial_modules == ["ai_readiness"]
    assert overall.score == 100
    assert overall.coverage_percent == 50
    assert overall.is_partial is True
    assert "1 of 2" in overall.note


def test_weighted_overall_uses_completed_modules_only():
    technical = finalize_module("technical_seo", [], checks_total=10, checks_run=10)  # 100, weight .20
    security = finalize_module("security", [_finding("sec_hsts_missing", "high", "security")],
                               checks_total=9, checks_run=9)  # 82, weight .10
    ai_partial = finalize_module("ai_readiness", [], checks_total=5, checks_run=4)  # partial, excluded
    performance = finalize_module("performance", [], checks_total=1, checks_run=0)  # not run
    overall = compute_overall([technical, ai_partial, security, performance])
    expected = round((100 * 0.20 + 82 * 0.10) / (0.20 + 0.10))
    assert overall.score == expected
    assert overall.grade == "A"
    assert overall.coverage_percent == 50
    assert set(overall.scored_modules) == {"technical_seo", "security"}
    assert overall.partial_modules == ["ai_readiness"]
    assert overall.not_run_modules == ["performance"]


def test_score_findings_deduplicates_rules_and_ignores_info():
    findings = [
        _finding("rule_a", "high"),
        _finding("rule_a", "high"),
        _finding("rule_b", "low"),
        _finding("rule_c", "info"),
    ]
    assert score_findings(findings) == 100 - 18 - 4


def test_all_not_run_modules_mean_no_overall_score():
    performance = finalize_module("performance", [], checks_total=1, checks_run=0)
    structured = finalize_module("structured_data", [], checks_total=4, checks_run=0)
    overall = compute_overall([performance, structured])
    assert overall.score is None
    assert overall.grade == "NOT RATED"
    assert "not available" in overall.note.lower()


def test_fail_on_threshold_filters_findings():
    findings = [_finding("a", "critical"), _finding("b", "high"), _finding("c", "medium"), _finding("d", "info")]
    assert {f.rule_id for f in findings_at_or_above(findings, "high")} == {"a", "b"}
    assert {f.rule_id for f in findings_at_or_above(findings, "critical")} == {"a"}
    assert findings_at_or_above(findings, "none") == []


def test_compare_reports_detects_new_resolved_and_worsened():
    baseline_modules = [{
        "module": "technical_seo",
        "name": "Technical SEO",
        "findings": [
            {"rule_id": "seo_title_missing", "module": "technical_seo", "severity": "medium",
             "title": "Missing title"},
            {"rule_id": "seo_old_rule", "module": "technical_seo", "severity": "low", "title": "Old"},
        ],
    }]
    baseline = {
        "generated_at": "2026-12-17T00:00:00Z",
        "target": "https://example.com/",
        "overall": {"score": 75},
        "modules": baseline_modules,
    }
    current_module = finalize_module(
        "technical_seo",
        [_finding("seo_title_missing", "high"), _finding("seo_h1_missing", "high")],
        checks_total=10, checks_run=10,
    )
    report = _report([current_module])
    comparison = compare_to_baseline(report, baseline)
    assert {item["rule_id"] for item in comparison["new_findings"]} == {"seo_h1_missing"}
    assert [item["rule_id"] for item in comparison["resolved_findings"]] == ["seo_old_rule"]
    assert comparison["worsened_findings"][0]["rule_id"] == "seo_title_missing"
    assert comparison["worsened_findings"][0]["from"] == "medium"
    assert comparison["worsened_findings"][0]["to"] == "high"
    assert comparison["score_delta"] == report.overall.score - 75

    regressions_high = comparison_regressions(comparison, "high")
    assert len(regressions_high) == 2
    assert comparison_regressions(comparison, "critical") == []
    assert comparison_regressions(comparison, "none") == []


def test_render_json_is_valid_and_versioned():
    module = finalize_module("technical_seo", [], checks_total=10, checks_run=10)
    report = _report([module])
    parsed = json.loads(render_json(report))
    assert parsed["schema_version"] == "1.0"
    assert parsed["tool_version"] == "0.1.0"
    assert parsed["overall"]["score"] == 100
    assert parsed["modules"][0]["status"] == "completed"


def test_render_markdown_contains_key_sections():
    module = finalize_module("technical_seo", [_finding("seo_title_missing", "high")], checks_total=10, checks_run=10)
    not_run = finalize_module("performance", [], checks_total=1, checks_run=0)
    report = _report([module, not_run])
    markdown = render_markdown(report)
    assert "# OpenWebQuality report" in markdown
    assert "| Module | Status | Score | Checks | Summary |" in markdown
    assert "NOT RUN" in markdown
    assert "Not scored" in markdown
    assert "AI Search Readiness vs AI visibility" in markdown
    assert "How to fix" in markdown


def test_render_html_escapes_untrusted_content_and_shows_not_run():
    evil = "<script>alert('xss')</script>"
    module = finalize_module(
        "technical_seo",
        [_finding("seo_title_missing", "high", evidence={"snippet": evil}),
         _finding("seo_meta_description_missing", "medium", evidence={"snippet": evil})],
        checks_total=10, checks_run=10,
    )
    not_run = finalize_module("performance", [], checks_total=1, checks_run=0, notes=["tool missing"])
    report = _report([module, not_run])
    html_output = render_html(report)
    assert evil not in html_output
    assert "&lt;script&gt;alert(&#x27;xss&#x27;)&lt;/script&gt;" in html_output
    assert "AI Search Readiness is not AI visibility" in html_output
    assert "NOT SCORED" in html_output
    assert "Not run" in html_output
    assert "OpenWebQuality" in html_output
    assert "<style>" in html_output
    assert "<main>" in html_output
    assert 'role="progressbar"' in html_output
    assert 'aria-valuenow=' in html_output


def test_report_datetime_is_utc_iso():
    stamp = utc_now()
    parsed = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    assert parsed.tzinfo == UTC


def test_render_sarif_is_valid_2_1_and_maps_levels():
    findings = [
        Finding(rule_id="seo_title_missing", module="technical_seo", severity="critical",
                title="Critical: Missing title", message="No title element.", how_to_fix="Add a unique title.",
                instances=[Instance(url="https://example.com/page one", evidence={})], affected_count=1,
                references=["https://example.com/docs", "javascript:alert(1)"]),
        Finding(rule_id="seo_title_too_long", module="technical_seo", severity="high",
                title="High: Long title", message="The title is too long.", how_to_fix="Shorten the title.",
                instances=[Instance(url="https://example.com/", evidence={})], affected_count=1,
                references=["javascript:alert(1)"]),
        Finding(rule_id="seo_meta_description_missing", module="technical_seo", severity="medium",
                title="Medium: Missing description", message="No meta description.", how_to_fix="Add one.",
                instances=[], affected_count=2),
        Finding(rule_id="seo_canonical_missing", module="technical_seo", severity="low",
                title="Low: Missing canonical", message="No canonical link.", how_to_fix="Add a canonical link.",
                instances=[Instance(url="https://example.com/", evidence={})], affected_count=1),
        Finding(rule_id="seo_info_note", module="technical_seo", severity="info",
                title="Info: Optional file", message="Optional file missing.", how_to_fix="Consider adding it.",
                instances=[Instance(url="https://example.com/", evidence={})], affected_count=1),
    ]
    module = finalize_module("technical_seo", findings, checks_total=10, checks_run=10)
    report = _report([module])
    sarif = json.loads(render_sarif(report))
    assert sarif["version"] == "2.1.0"
    assert sarif["$schema"].endswith("sarif-2.1.0.json")
    run = sarif["runs"][0]
    assert run["tool"]["driver"]["name"] == "OpenWebQuality"
    assert run["invocations"][0]["executionSuccessful"] is True
    rules = run["tool"]["driver"]["rules"]
    assert len(rules) == 5
    assert len(run["results"]) == 5
    levels = {item["ruleId"]: item["level"] for item in run["results"]}
    assert levels == {
        "seo_title_missing": "error",
        "seo_title_too_long": "error",
        "seo_meta_description_missing": "warning",
        "seo_canonical_missing": "note",
        "seo_info_note": "note",
    }
    by_rule = {item["ruleId"]: item for item in run["results"]}
    for item in run["results"]:
        rule = rules[item["ruleIndex"]]
        assert rule["id"] == item["ruleId"]
        assert rule["defaultConfiguration"]["level"] == item["level"]
        assert rule["properties"]["severity"] == item["properties"]["severity"]
        assert rule["properties"]["module"] == "technical_seo"
        assert item["locations"][0]["physicalLocation"]["artifactLocation"]["uri"]
    title_location = by_rule["seo_title_missing"]["locations"][0]["physicalLocation"]["artifactLocation"]["uri"]
    assert title_location == "https://example.com/page%20one"
    assert rules[by_rule["seo_title_missing"]["ruleIndex"]]["helpUri"] == "https://example.com/docs"
    assert "helpUri" not in rules[by_rule["seo_title_too_long"]["ruleIndex"]]
    fallback_location = by_rule["seo_meta_description_missing"]["locations"][0]
    assert fallback_location["physicalLocation"]["artifactLocation"]["uri"] == "https://example.com/"
    assert run["properties"]["overall_score"] == report.overall.score
    assert run["properties"]["schema_version"] == "1.0"
    assert run["properties"]["coverage_percent"] == 100
