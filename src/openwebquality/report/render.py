"""Render an AuditReport as JSON, Markdown and a self-contained HTML report."""

from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlsplit

from ..models import SEVERITIES, AuditReport, Finding, ModuleResult

TEMPLATE_CSS = Path(__file__).resolve().parent.parent / "templates" / "report.css"


def render_json(report: AuditReport) -> str:
    return json.dumps(report.to_dict(), indent=2, ensure_ascii=False, default=str) + "\n"


SARIF_LEVELS = {
    "critical": "error",
    "high": "error",
    "medium": "warning",
    "low": "note",
    "info": "note",
}


def _sarif_uri(value: str | None, fallback: str) -> str:
    raw = (value or "").strip() or fallback
    if not raw.lower().startswith(("http://", "https://")):
        raw = fallback
    return quote(raw, safe=":/?#[]@!$&'()*+,;=%")


def _sarif_help_uri(references: list[str]) -> str | None:
    for reference in references:
        candidate = (reference or "").strip()
        if candidate.lower().startswith(("http://", "https://")):
            return quote(candidate, safe=":/?#[]@!$&'()*+,;=%")
    return None


def render_sarif(report: AuditReport) -> str:
    """Render findings as SARIF 2.1.0 for developer tooling.

    Locations point to the audited URL of each affected instance. The schema is
    the standard SARIF 2.1.0 shape; severity levels map critical/high to error,
    medium to warning, and low/info to note. The original severity remains in
    result properties.
    """
    rules: list[dict[str, Any]] = []
    rule_index: dict[str, int] = {}
    results: list[dict[str, Any]] = []
    for module in report.modules:
        for finding in module.findings:
            level = SARIF_LEVELS.get(finding.severity, "note")
            if finding.rule_id not in rule_index:
                rule_index[finding.rule_id] = len(rules)
                rule: dict[str, Any] = {
                    "id": finding.rule_id,
                    "shortDescription": {"text": finding.title},
                    "fullDescription": {"text": finding.message},
                    "help": {"text": finding.how_to_fix},
                    "defaultConfiguration": {"level": level},
                    "properties": {
                        "severity": finding.severity,
                        "module": module.module,
                        "tags": ["web-quality", module.module],
                    },
                }
                help_uri = _sarif_help_uri(finding.references)
                if help_uri:
                    rule["helpUri"] = help_uri
                rules.append(rule)
            locations: list[dict[str, Any]] = []
            seen_uris: set[str] = set()
            for instance in finding.instances:
                uri = _sarif_uri(instance.url, report.final_url)
                if uri in seen_uris:
                    continue
                seen_uris.add(uri)
                locations.append({"physicalLocation": {"artifactLocation": {"uri": uri}}})
            if not locations:
                locations.append({
                    "physicalLocation": {
                        "artifactLocation": {"uri": _sarif_uri(report.final_url, report.final_url)}
                    }
                })
            results.append({
                "ruleId": finding.rule_id,
                "ruleIndex": rule_index[finding.rule_id],
                "level": level,
                "message": {
                    "text": (
                        f"{finding.title}. {finding.message} How to fix: {finding.how_to_fix} "
                        f"(Affected: {finding.affected_count})"
                    )
                },
                "locations": locations,
                "properties": {
                    "severity": finding.severity,
                    "module": module.module,
                    "affected_count": finding.affected_count,
                },
            })
    overall = report.overall
    run = {
        "tool": {
            "driver": {
                "name": "OpenWebQuality",
                "version": report.tool_version,
                "rules": rules,
            }
        },
        "automationDetails": {"id": "openwebquality/audit"},
        "invocations": [{"executionSuccessful": True, "endTimeUtc": report.generated_at}],
        "results": results,
        "properties": {
            "target": report.target,
            "final_url": report.final_url,
            "overall_score": overall.score,
            "grade": overall.grade,
            "coverage_percent": overall.coverage_percent,
            "is_partial": overall.is_partial,
            "schema_version": report.schema_version,
            "generated_at": report.generated_at,
        },
    }
    sarif = {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [run],
    }
    return json.dumps(sarif, indent=2, ensure_ascii=False, default=str) + "\n"


def _md_cell(value: Any) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ")


def render_markdown(report: AuditReport) -> str:
    data = report.to_dict()
    lines: list[str] = []
    host = urlsplit(report.final_url).netloc or report.final_url
    lines.append(f"# OpenWebQuality report — {host}")
    lines.append("")
    lines.append(f"- Target: {report.target}")
    lines.append(f"- Final URL: {report.final_url}")
    lines.append(f"- Generated: {report.generated_at}")
    lines.append(f"- Tool version: {report.tool_version} (schema {report.schema_version})")
    overall = report.overall
    score_text = f"{overall.score}/100 (grade {overall.grade})" if overall.score is not None else "NOT RATED"
    lines.append(f"- Overall score: {score_text}")
    lines.append(f"- Coverage: {overall.coverage_percent}% of modules fully completed")
    lines.append(f"- {overall.note}")
    lines.append("")
    lines.append(
        "> **AI Search Readiness vs AI visibility:** This report measures technical readiness "
        "(can AI crawlers access, parse and quote the content?). It does not measure citations, "
        "rankings or visibility in AI answers."
    )
    lines.append("")

    lines.append("## Module overview")
    lines.append("")
    lines.append("| Module | Status | Score | Checks | Summary |")
    lines.append("| --- | --- | --- | --- | --- |")
    for module in report.modules:
        score = f"{module.score}/100" if module.score is not None else "Not scored"
        status = module.status.upper().replace("_", " ")
        lines.append(
            f"| {_md_cell(module.name)} | {status} | {score} | {module.checks_run}/{module.checks_total} | "
            f"{_md_cell(module.summary)} |"
        )
    lines.append("")

    if report.comparison:
        comp = report.comparison
        lines.append("## Comparison with baseline")
        lines.append("")
        lines.append(f"- Baseline generated: {comp.get('baseline_generated_at')}")
        lines.append(f"- Baseline score: {comp.get('baseline_score')} → Current: {comp.get('current_score')} "
                     f"(delta: {comp.get('score_delta')})")
        lines.append(f"- New findings: {len(comp.get('new_findings', []))}")
        lines.append(f"- Resolved findings: {len(comp.get('resolved_findings', []))}")
        lines.append(f"- Worsened findings: {len(comp.get('worsened_findings', []))}")
        for item in comp.get("new_findings", []):
            lines.append(f"  - NEW [{str(item.get('severity', '')).upper()}] {item.get('module')}: {item.get('rule_id')} — {item.get('title')}")
        for item in comp.get("worsened_findings", []):
            lines.append(f"  - WORSENED {item.get('title')} ({item.get('from')} → {item.get('to')})")
        lines.append("")

    lines.append("## Findings")
    lines.append("")
    any_findings = False
    for module in report.modules:
        if not module.findings:
            continue
        any_findings = True
        lines.append(f"### {module.name}")
        lines.append("")
        for finding in module.findings:
            any_findings = True
            lines.append(f"#### [{finding.severity.upper()}] {finding.title}")
            lines.append("")
            lines.append(f"- Rule: `{finding.rule_id}`")
            lines.append(f"- Affected: {finding.affected_count}")
            lines.append("")
            lines.append(finding.message)
            lines.append("")
            lines.append(f"**How to fix:** {finding.how_to_fix}")
            lines.append("")
            for instance in finding.instances[:3]:
                evidence = json.dumps(instance.evidence, ensure_ascii=False, sort_keys=True)
                lines.append(f"- `{instance.url}` — `{evidence[:400]}`")
            if finding.affected_count > len(finding.instances[:3]):
                lines.append(f"- … and {finding.affected_count - len(finding.instances[:3])} more affected item(s).")
            if finding.references:
                lines.append("- References: " + ", ".join(finding.references))
            lines.append("")
    if not any_findings:
        lines.append("No findings were recorded.")
        lines.append("")

    lines.append("## Coverage notes")
    lines.append("")
    for module in report.modules:
        if module.notes:
            lines.append(f"**{module.name}**")
            for note in module.notes:
                lines.append(f"- {note}")
            lines.append("")

    lines.append("## Pages audited")
    lines.append("")
    lines.append("| URL | Status | Content-Type | Bytes | ms | Error |")
    lines.append("| --- | --- | --- | --- | --- | --- |")
    for page in data.get("pages", []):
        lines.append(
            f"| {_md_cell(page.get('final_url'))} | {page.get('status_code')} | "
            f"{_md_cell(page.get('content_type') or '')} | {page.get('bytes')} | "
            f"{page.get('elapsed_ms')} | {_md_cell(page.get('error') or '')} |"
        )
    lines.append("")
    lines.append("## Method and limits")
    lines.append("")
    opts = report.options or {}
    lines.append(f"- Read-only GET requests; max pages: {opts.get('max_pages')}; delay: {opts.get('delay')}s.")
    lines.append("- URL and redirect validation with SSRF protection (private/loopback targets blocked).")
    lines.append("- Scores include only fully completed modules. Partial and not-run modules are never scored.")
    lines.append("- Lighthouse performance uses mobile lab conditions on the main page.")
    lines.append("- axe-core accessibility scan runs on the main page in a desktop viewport.")
    lines.append(f"- Generated locally with OpenWebQuality {report.tool_version} (MIT License).")
    lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# HTML
# ---------------------------------------------------------------------------

def _e(value: Any) -> str:
    return html.escape(str(value if value is not None else ""), quote=True)


def _json_block(value: Any, limit: int = 900) -> str:
    text = json.dumps(value, ensure_ascii=False, indent=2, default=str)
    if len(text) > limit:
        text = text[: limit - 1] + "…"
    return _e(text)


def _safe_ref(url: str) -> str | None:
    lowered = url.lower()
    if lowered.startswith("https://") or lowered.startswith("http://"):
        return _e(url)
    return None


def _status_label(status: str) -> str:
    return {"completed": "Completed", "partial": "Partial", "not_run": "Not run"}.get(status, status)


def _severity_chips(module: ModuleResult) -> str:
    counts = module.severity_counts()
    chips = []
    for name in SEVERITIES:
        if counts[name]:
            chips.append(f'<span class="badge sev-{name}">{name} {counts[name]}</span>')
    return "".join(chips)


def _module_card(module: ModuleResult) -> str:
    status = module.status
    badge_class = {"completed": "completed", "partial": "partial", "not_run": "not_run"}[status]
    if module.score is not None:
        score_html = (
            f'<div class="module-score-row"><span class="module-score">{module.score}</span>'
            f'<span class="module-score-unit">/ 100 · '
            f'{"partial coverage" if status == "partial" else "weighted"}</span></div>'
        )
    else:
        score_html = (
            '<div class="module-score-row"><span class="module-score na">NOT SCORED</span>'
            '<span class="module-score-unit">module not run</span></div>'
        )
    coverage = module.coverage_percent
    notes_html = ""
    if module.notes:
        items = "".join(f"<li>{_e(note)}</li>" for note in module.notes)
        notes_html = (
            f'<details class="notes"><summary>Coverage notes ({len(module.notes)})</summary>'
            f"<ul>{items}</ul></details>"
        )
    sev_chips = _severity_chips(module)
    sev_block = f'<div class="module-meta">{sev_chips}</div>' if sev_chips else ""
    affected_total = sum(finding.affected_count for finding in module.findings)
    findings_pill = (
        f'<span class="meta-pill">{affected_total} affected</span>'
        if module.findings else '<span class="meta-pill">No findings</span>'
    )
    return f"""
    <article class="module-card" id="module-{_e(module.module)}">
      <div class="module-top">
        <span class="module-name">{_e(module.name)}</span>
        <span class="badge {badge_class}">{_e(_status_label(status))}</span>
      </div>
      {score_html}
      <div class="coverage" role="progressbar" aria-valuenow="{coverage}" aria-valuemin="0" aria-valuemax="100" aria-label="Checks executed: {coverage}%"><span style="width:{coverage}%"></span></div>
      <p class="module-summary">{_e(module.summary)}</p>
      <div class="module-meta">
        <span class="meta-pill">{module.checks_run}/{module.checks_total} checks</span>
        <span class="meta-pill">{coverage}% coverage</span>
        {findings_pill}
      </div>
      {sev_block}
      {notes_html}
    </article>"""


def _finding_html(finding: Finding) -> str:
    open_attr = " open" if finding.severity in ("critical", "high") else ""
    instances = finding.instances or []
    evidence_blocks = []
    for instance in instances:
        url = instance.url or ""
        evidence = instance.evidence or {}
        evidence_blocks.append(
            '<div class="instance">'
            f'<span class="inst-url">{_e(url)}</span>'
            + (f"<pre>{_json_block(evidence)}</pre>" if evidence else "")
            + "</div>"
        )
    hidden = max(0, finding.affected_count - len(instances))
    more = f'<p class="more-instances">+ {hidden} more affected item(s) not shown in this excerpt.</p>' if hidden else ""
    refs = ""
    safe_refs = [ref for ref in (_safe_ref(item) for item in finding.references) if ref]
    if safe_refs:
        links = " · ".join(f'<a href="{ref}" rel="noopener noreferrer">{ref}</a>' for ref in safe_refs)
        refs = f'<p class="refs">Reference: {links}</p>'
    return f"""
    <details class="finding sev-{_e(finding.severity)}"{open_attr}>
      <summary>
        <span class="badge sev-{_e(finding.severity)}">{_e(finding.severity)}</span>
        <span class="finding-title">{_e(finding.title)}</span>
        <span class="affected">{finding.affected_count} affected</span>
      </summary>
      <div class="finding-body">
        <p>{_e(finding.message)}</p>
        <div class="fix"><strong>How to fix</strong><p>{_e(finding.how_to_fix)}</p></div>
        {f'<div class="evidence-list">{"".join(evidence_blocks)}</div>' if evidence_blocks else ''}
        {more}
        {refs}
        <p class="refs">Rule: <span class="mono">{_e(finding.rule_id)}</span></p>
      </div>
    </details>"""


def _comparison_html(comparison: dict[str, Any]) -> str:
    delta = comparison.get("score_delta")
    delta_text = "n/a" if delta is None else f"{delta:+d}"
    new_items = comparison.get("new_findings", [])
    worsened = comparison.get("worsened_findings", [])
    resolved = comparison.get("resolved_findings", [])
    rows = []
    for item in new_items:
        rows.append(
            f'<details class="finding sev-{_e(item.get("severity"))}"><summary>'
            f'<span class="badge sev-{_e(item.get("severity"))}">new</span>'
            f'<span class="finding-title">{_e(item.get("title") or item.get("rule_id"))}</span>'
            f'<span class="affected">{_e(item.get("module"))} · {_e(item.get("rule_id"))}</span></summary></details>'
        )
    for item in worsened:
        rows.append(
            f'<details class="finding sev-{_e(item.get("to"))}"><summary>'
            f'<span class="badge sev-{_e(item.get("to"))}">worsened</span>'
            f'<span class="finding-title">{_e(item.get("title"))}</span>'
            f'<span class="affected">{_e(item.get("from"))} → {_e(item.get("to"))}</span></summary></details>'
        )
    detail = "".join(rows) if rows else '<p class="module-summary">No new or worsened findings at any severity.</p>'
    return f"""
    <section>
      <div class="section-head">
        <h2>Comparison with baseline</h2>
        <p>Baseline generated {_e(comparison.get("baseline_generated_at") or "unknown")}</p>
      </div>
      <div class="compare-grid">
        <div class="stat"><div class="label">Baseline score</div><div class="value">{_e(comparison.get("baseline_score") if comparison.get("baseline_score") is not None else "—")}</div></div>
        <div class="stat"><div class="label">Current score</div><div class="value">{_e(comparison.get("current_score") if comparison.get("current_score") is not None else "—")}</div></div>
        <div class="stat"><div class="label">Score delta</div><div class="value">{_e(delta_text)}</div></div>
        <div class="stat"><div class="label">New findings</div><div class="value">{len(new_items)}</div></div>
        <div class="stat"><div class="label">Resolved</div><div class="value">{len(resolved)}</div></div>
        <div class="stat"><div class="label">Worsened</div><div class="value">{len(worsened)}</div></div>
      </div>
      <div style="margin-top:12px">{detail}</div>
    </section>"""


def render_html(report: AuditReport) -> str:
    try:
        css = TEMPLATE_CSS.read_text(encoding="utf-8")
    except OSError:
        css = ""
    overall = report.overall
    host = urlsplit(report.final_url).netloc or report.final_url
    score_value = overall.score if overall.score is not None else 0
    score_display = str(overall.score) if overall.score is not None else "—"
    card_class = "score-card" + (" no-score" if overall.score is None else "")
    scored_count = len(overall.scored_modules)
    total_modules = len(report.modules)
    chips = [
        f'<span class="chip {"ok" if not overall.is_partial else "warn"}">'
        f'{scored_count} of {total_modules} modules fully scored</span>',
        f'<span class="chip">Coverage {overall.coverage_percent}%</span>',
        f'<span class="chip">Schema v{_e(report.schema_version)}</span>',
    ]
    if overall.not_run_modules:
        chips.append(f'<span class="chip muted">{len(overall.not_run_modules)} module(s) not run</span>')
    cards = "".join(_module_card(module) for module in report.modules)

    finding_groups = []
    for module in report.modules:
        if not module.findings:
            continue
        items = "".join(_finding_html(finding) for finding in module.findings)
        finding_groups.append(
            f'<div class="finding-group"><h3>{_e(module.name)} · {len(module.findings)} rule(s)</h3>{items}</div>'
        )
    findings_html = (
        "".join(finding_groups)
        if finding_groups
        else '<div class="empty">No findings were recorded for the checks that ran.</div>'
    )

    page_rows = []
    for page in report.to_dict().get("pages", []):
        status = page.get("status_code")
        status_class = "status-200" if isinstance(status, int) and 200 <= status < 400 else "status-error"
        page_rows.append(
            "<tr>"
            f'<td class="mono">{_e(page.get("final_url"))}</td>'
            f'<td class="{status_class}">{_e(status)}</td>'
            f'<td class="mono">{_e(page.get("content_type") or "—")}</td>'
            f'<td>{_e(page.get("bytes"))}</td>'
            f'<td>{_e(page.get("elapsed_ms"))}</td>'
            f'<td class="mono">{_e(page.get("error") or "—")}</td>'
            "</tr>"
        )
    pages_html = (
        '<div class="table-wrap"><table><thead><tr><th>URL</th><th>Status</th><th>Content-Type</th>'
        "<th>Bytes</th><th>ms</th><th>Error</th></tr></thead><tbody>"
        + "".join(page_rows)
        + "</tbody></table></div>"
    )

    coverage_items = []
    for module in report.modules:
        if module.notes:
            coverage_items.append(
                f"<li><strong>{_e(module.name)}:</strong> " + " ".join(_e(note) for note in module.notes) + "</li>"
            )
    coverage_html = (
        "<ul>" + "".join(coverage_items) + "</ul>"
        if coverage_items
        else "<p>No coverage limitations were recorded.</p>"
    )

    opts = report.options or {}
    comparison_section = _comparison_html(report.comparison) if report.comparison else ""
    generated_host_title = f"OpenWebQuality report — {host}"

    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="generator" content="OpenWebQuality {_e(report.tool_version)}">
  <title>{_e(generated_host_title)}</title>
  <style>{css}</style>
</head>
<body>
  <div class="wrap">
    <header class="hero">
      <div class="brandbar">
        <span class="brand-mark">OW</span>
        <span class="brand-name">OpenWebQuality</span>
        <span class="brand-version">v{_e(report.tool_version)}</span>
      </div>
      <div class="hero-grid">
        <div>
          <p class="eyebrow">Web quality &amp; AI search readiness report</p>
          <h1>{_e(host)}</h1>
          <p class="target-url"><a href="{_e(report.final_url)}" rel="noopener noreferrer">{_e(report.final_url)}</a></p>
          <p class="meta">Generated {_e(report.generated_at)} · {len(report.to_dict().get("pages", []))} page(s) audited · Read-only audit</p>
          <div class="chips">{"".join(chips)}</div>
        </div>
        <div class="{card_class}">
          <div class="score-ring" style="--value:{score_value}">
            <div class="score-inner">
              <span class="score-value">{_e(score_display)}</span>
              <span class="score-max">out of 100</span>
            </div>
          </div>
          <div class="grade">Grade {_e(overall.grade)}</div>
          <p class="score-note">{_e(overall.note)}</p>
        </div>
      </div>
    </header>

    <main>
    <section>
      <div class="callout">
        <span class="dot"></span>
        <div><strong>AI Search Readiness is not AI visibility.</strong> The AI module verifies whether AI crawlers
        can access, parse and quote the content (robots rules per bot, live access probes, server-rendered text,
        llms.txt). It does not measure citations, rankings or how often an AI answer mentions this site.</div>
      </div>
    </section>

    {comparison_section}

    <section>
      <div class="section-head">
        <h2>Module overview</h2>
        <p>Only fully completed modules count toward the overall score.</p>
      </div>
      <div class="module-grid">{cards}</div>
    </section>

    <section>
      <div class="section-head">
        <h2>Findings</h2>
        <p>Each finding includes evidence and a concrete fix. Critical and high findings are expanded by default.</p>
      </div>
      {findings_html}
    </section>

    <section>
      <div class="section-head">
        <h2>Pages audited</h2>
        <p>Read-only responses captured during this run.</p>
      </div>
      {pages_html}
    </section>

    <section class="method">
      <h2>Method, coverage and limits</h2>
      <ul>
        <li>Target: <code>{_e(report.target)}</code> · Max pages: <code>{_e(opts.get("max_pages"))}</code> ·
            Delay between requests: <code>{_e(opts.get("delay"))}s</code> · Renderer: <code>{_e(opts.get("render"))}</code> ·
            Lighthouse: <code>{_e(opts.get("lighthouse"))}</code></li>
        <li>Read-only GET requests only. Every URL and redirect hop is validated with SSRF protection; private,
            loopback and link-local targets are blocked unless explicitly allowed for local tests.</li>
        <li>Scores are deterministic: 100 minus a fixed penalty per unique failing rule. Partial and not-run modules
            never add points and are excluded from the overall score.</li>
        <li>Performance uses a local Lighthouse mobile audit on the main page (lab data, not field data).
            Accessibility uses static checks on all crawled pages plus axe-core on the main page in a desktop viewport.</li>
        <li>Basic Security is a configuration review of the main page (HTTPS, headers, mixed content, cookie flags).
            It is not a vulnerability scan or penetration test.</li>
      </ul>
      <h2 style="margin-top:18px;font-size:15px">Coverage notes</h2>
      {coverage_html}
    </section>
    </main>

    <footer>
      <span><strong>OpenWebQuality</strong> {_e(report.tool_version)} · MIT License · Generated locally</span>
      <span>No data leaves your machine. Report schema v{_e(report.schema_version)}.</span>
    </footer>
  </div>
</body>
</html>
"""
