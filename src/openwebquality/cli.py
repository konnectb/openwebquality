"""Command line interface for OpenWebQuality."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .audit import run_audit
from .config import AuditOptions
from .crawler import CrawlError
from .profiles import load_profiles_file, parse_profile_argument
from .report import render_html, render_json, render_markdown, render_sarif
from .scoring import comparison_regressions, findings_at_or_above

EXIT_OK = 0
EXIT_ERROR = 1
EXIT_GATE_FAILED = 2
SUPPORTED_FORMATS = ("html", "json", "md", "sarif")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="openwebquality",
        description="Reproducible, evidence-backed web quality and AI-search readiness audits.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    subparsers = parser.add_subparsers(dest="command", required=True)

    audit = subparsers.add_parser("audit", help="Audit a website (read-only).")
    audit.add_argument("url", help="Target URL (http or https).")
    audit.add_argument("--max-pages", type=int, default=1, help="Maximum same-origin pages to crawl (1-25, default 1).")
    audit.add_argument("--format", dest="formats", default="html,json,md",
                       help="Comma-separated output formats: html,json,md,sarif (default html,json,md).")
    audit.add_argument("--output", default="reports", help="Output directory (default ./reports).")
    audit.add_argument("--compare", metavar="BASELINE_JSON",
                       help="Compare against a previous report.json and flag regressions.")
    audit.add_argument("--fail-on", choices=["critical", "high", "medium", "low", "info", "none"], default="none",
                       help="Exit with code 2 when a finding at or above this severity exists (default none).")
    audit.add_argument("--timeout", type=float, default=15.0, help="Per-request timeout in seconds (default 15).")
    audit.add_argument("--delay", type=float, default=0.5,
                       help="Minimum delay between requests to the target in seconds (default 0.5).")
    audit.add_argument("--check-links", type=int, default=10,
                       help="Maximum internal links to verify per run (0-50, default 10).")
    audit.add_argument("--render", choices=["auto", "on", "off"], default="auto",
                       help="Playwright render + axe-core scan: auto, on or off (default auto).")
    audit.add_argument("--lighthouse", choices=["auto", "on", "off"], default="auto",
                       help="Local Lighthouse performance audit: auto, on or off (default auto).")
    audit.add_argument("--lighthouse-runs", type=int, default=1,
                       help="Number of sequential Lighthouse runs; the median is used (1-5, default 1).")
    audit.add_argument("--owner-authorized", action="store_true",
                       help="Allow crawling paths disallowed by robots.txt (only for sites you own or are authorized to audit).")
    audit.add_argument("--profiles", metavar="OWQ_TOML",
                       help="TOML file with owner-declared profile URLs ([profiles] facebook = \"...\"). "
                            "Validated for shape and consistency; profiles are never fetched.")
    audit.add_argument("--profile", action="append", default=[], metavar="PLATFORM=URL",
                       help="Owner-declared profile URL, repeatable. Platforms: facebook, instagram, "
                            "tiktok, youtube, whatsapp, google_maps, linkedin, x.")
    audit.add_argument("--allow-private", action="store_true",
                       help="Allow loopback/private targets. Only for local tests and fixtures; never for untrusted URLs.")
    return parser


def _parse_formats(raw: str) -> list[str]:
    formats: list[str] = []
    for item in raw.split(","):
        value = item.strip().lower()
        if not value:
            continue
        if value == "markdown":
            value = "md"
        if value not in SUPPORTED_FORMATS:
            raise ValueError(f"Unsupported format: {value!r}. Use html, json, md or sarif.")
        if value not in formats:
            formats.append(value)
    if not formats:
        raise ValueError("At least one output format is required.")
    return formats


def _load_baseline(path: str) -> dict:
    baseline_path = Path(path)
    try:
        data = json.loads(baseline_path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ValueError(f"Baseline file not found: {baseline_path}") from exc
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Baseline file is not valid JSON: {exc}") from exc
    if not isinstance(data, dict) or "modules" not in data:
        raise ValueError("Baseline file is not an OpenWebQuality JSON report.")
    return data


def _write_outputs(report, formats: list[str], output_dir: Path) -> list[Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    renderers = {"html": (render_html, "report.html"), "json": (render_json, "report.json"),
                 "md": (render_markdown, "report.md"), "sarif": (render_sarif, "report.sarif")}
    written: list[Path] = []
    for fmt in formats:
        renderer, filename = renderers[fmt]
        path = output_dir / filename
        path.write_text(renderer(report), encoding="utf-8", newline="\n")
        written.append(path)
    return written


def _print_summary(report, written: list[Path], fail_on: str, regressions: list[dict]) -> None:
    overall = report.overall
    score = f"{overall.score}/100 ({overall.grade})" if overall.score is not None else "NOT RATED"
    print(f"OpenWebQuality v{report.tool_version} — {report.final_url}")
    print(f"Overall score: {score} · coverage {overall.coverage_percent}% · {overall.note}")
    for module in report.modules:
        module_score = f"{module.score}/100" if module.score is not None else "not scored"
        print(f"  - {module.name}: {module.status.upper()} ({module.checks_run}/{module.checks_total} checks, {module_score})")
    total_findings = sum(len(m.findings) for m in report.modules)
    counts = {name: 0 for name in ("critical", "high", "medium", "low", "info")}
    for finding in report.all_findings():
        counts[finding.severity] += 1
    summary = ", ".join(f"{counts[name]} {name}" for name in counts if counts[name]) or "none"
    print(f"Findings: {total_findings} unique rules ({summary})")
    if report.comparison:
        comp = report.comparison
        print(
            f"Comparison: baseline score {comp.get('baseline_score')} → {comp.get('current_score')} "
            f"(delta {comp.get('score_delta')}); new: {len(comp.get('new_findings', []))}; "
            f"resolved: {len(comp.get('resolved_findings', []))}; worsened: {len(comp.get('worsened_findings', []))}"
        )
    for path in written:
        print(f"Wrote {path}")
    if fail_on != "none":
        gated = findings_at_or_above(report.all_findings(), fail_on)
        if gated or regressions:
            print(f"Gate failed (--fail-on {fail_on}): {len(gated)} finding(s) at/above threshold, "
                  f"{len(regressions)} regression(s).")
        else:
            print(f"Gate passed (--fail-on {fail_on}).")


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command != "audit":
        parser.print_help()
        return EXIT_ERROR
    try:
        formats = _parse_formats(args.formats)
        declared_profiles = load_profiles_file(args.profiles) if args.profiles else {}
        for item in args.profile:
            platform, url = parse_profile_argument(item)
            declared_profiles[platform] = url
        options = AuditOptions(
            max_pages=args.max_pages,
            timeout=args.timeout,
            delay=args.delay,
            allow_private=args.allow_private,
            owner_authorized=args.owner_authorized,
            render=args.render,
            lighthouse=args.lighthouse,
            lighthouse_runs=args.lighthouse_runs,
            check_links=args.check_links,
            declared_profiles=declared_profiles,
        )
        baseline = _load_baseline(args.compare) if args.compare else None
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_ERROR

    try:
        report = run_audit(args.url, options, baseline=baseline)
    except CrawlError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_ERROR
    except KeyboardInterrupt:
        print("error: interrupted", file=sys.stderr)
        return EXIT_ERROR

    try:
        written = _write_outputs(report, formats, Path(args.output))
    except OSError as exc:
        print(f"error: could not write report: {exc}", file=sys.stderr)
        return EXIT_ERROR

    regressions = comparison_regressions(report.comparison, args.fail_on) if report.comparison else []
    _print_summary(report, written, args.fail_on, regressions)

    if args.fail_on != "none":
        gated = findings_at_or_above(report.all_findings(), args.fail_on)
        if gated or regressions:
            return EXIT_GATE_FAILED
    return EXIT_OK


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
