"""End-to-end crawler and CLI tests against a local loopback HTTP server."""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from openwebquality.cli import main


class Site:
    def __init__(self) -> None:
        self.routes: dict[str, tuple[int, dict[str, str], bytes]] = {}
        self.requests: list[tuple[str, str]] = []
        self.counts: dict[str, int] = {}
        self.base_url = ""

    def set_route(self, path: str, status: int, body: str, headers: dict[str, str] | None = None) -> None:
        merged = {"Content-Type": "text/html; charset=utf-8"}
        merged.update(headers or {})
        self.routes[path] = (status, merged, body.encode("utf-8"))


class Handler(BaseHTTPRequestHandler):
    server_version = "OwlTestServer"

    def log_message(self, *_args) -> None:  # keep test output quiet
        pass

    def do_GET(self) -> None:  # noqa: N802
        site: Site = self.server.site  # type: ignore[attr-defined]
        path = self.path.split("?", 1)[0]
        ua = self.headers.get("User-Agent", "")
        site.requests.append((path, ua))
        if path == "/" and "GPTBot" in ua:
            status, headers, body = 403, {"Content-Type": "text/plain"}, b"blocked"
        elif path == "/" and "ClaudeBot" in ua and site.counts.get("claude", 0) == 0:
            # Simulate one transient rate-limit response; the crawler retries once.
            site.counts["claude"] = 1
            status, headers, body = 429, {"Content-Type": "text/plain"}, b"slow down"
        else:
            if path == "/" and "ClaudeBot" in ua:
                site.counts["claude"] = site.counts.get("claude", 0) + 1
            status, headers, body = site.routes.get(path, (404, {"Content-Type": "text/plain"}, b"not found"))
        self.send_response(status)
        for key, value in headers.items():
            self.send_header(key, value)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


@pytest.fixture
def local_site():
    site = Site()
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.site = site  # type: ignore[attr-defined]
    site.base_url = f"http://127.0.0.1:{server.server_address[1]}"
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    base = site.base_url
    site.set_route(
        "/robots.txt", 200,
        f"User-agent: *\nAllow: /\nDisallow: /private\nSitemap: {base}/sitemap.xml\n",
        {"Content-Type": "text/plain"},
    )
    site.set_route(
        "/",
        200,
        f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
        <title>Local Test Site | Quality Fixture</title>
        <meta name="description" content="A local fixture page used to test the OpenWebQuality crawler and report pipeline.">
        <link rel="canonical" href="{base}/">
        </head><body><h1>Local fixture homepage</h1>
        <p>This page contains enough visible text to be treated as a real page by the audit checks.
        It links to a second page, a broken page and a private area that must never be fetched by the crawler.</p>
        <h2>Useful links</h2>
        <ul><li><a href="/page2">Second page</a></li><li><a href="/broken">Broken link</a></li>
        <li><a href="/private">Private area</a></li></ul></body></html>""",
    )
    site.set_route(
        "/page2",
        200,
        f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
        <title>Second Page | Local Test Site</title>
        <meta name="description" content="Second local fixture page used to verify multi-page crawling limits.">
        <link rel="canonical" href="{base}/page2"></head>
        <body><h1>Second page</h1><p>More than three hundred characters of visible body text are not strictly
        necessary here, but this second page exists to prove that same-origin discovery and the max-pages limit
        work correctly without touching the private area or external hosts.</p></body></html>""",
    )
    site.set_route("/private", 200, "<html><body>secret</body></html>")
    site.set_route("/broken", 404, "missing", {"Content-Type": "text/plain"})
    site.set_route("/sitemap.xml", 200, f"<urlset><url><loc>{base}/</loc></url></urlset>",
                   {"Content-Type": "application/xml"})
    try:
        yield site
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def _run_cli(args: list[str], capsys) -> tuple[int, str, str]:
    code = main(args)
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def test_cli_audit_writes_reports_and_respects_policy(local_site, tmp_path, capsys):
    out_dir = tmp_path / "reports"
    code, out, err = _run_cli(
        [
            "audit", local_site.base_url + "/", "--allow-private", "--delay", "0",
            "--render", "off", "--lighthouse", "off", "--max-pages", "2",
            "--output", str(out_dir),
        ],
        capsys,
    )
    assert code == 0, err
    assert (out_dir / "report.html").exists()
    assert (out_dir / "report.json").exists()
    assert (out_dir / "report.md").exists()
    assert "Overall score" in out

    report = json.loads((out_dir / "report.json").read_text(encoding="utf-8"))
    assert report["schema_version"] == "1.0"
    assert report["target"].startswith("http://127.0.0.1")
    paths = [item["final_url"] for item in report["pages"]]
    assert len(paths) == 2
    assert any(path.endswith("/page2") for path in paths)
    requested_paths = [path for path, _ua in local_site.requests]
    assert "/private" not in requested_paths
    assert requested_paths.count("/") >= 6  # normal page + bot probes

    modules = {item["module"]: item for item in report["modules"]}
    # Modules that could not run are never scored and never add points.
    assert modules["performance"]["status"] == "not_run"
    assert modules["performance"]["score"] is None
    assert modules["performance"]["checks_run"] == 0
    assert modules["ai_readiness"]["status"] == "partial"
    assert modules["ai_readiness"]["score"] is not None
    assert "ai_readiness" not in report["overall"]["scored_modules"]
    assert "performance" not in report["overall"]["scored_modules"]
    assert report["overall"]["is_partial"] is True
    assert set(report["overall"]["scored_modules"]) == {
        "technical_seo", "structured_data", "social_meta", "security"
    }

    technical = {f["rule_id"]: f for f in modules["technical_seo"]["findings"]}
    assert "seo_broken_internal_links" in technical
    assert technical["seo_broken_internal_links"]["severity"] == "high"
    ai = {f["rule_id"]: f for f in modules["ai_readiness"]["findings"]}
    assert "ai_bot_access_failed" in ai
    failed_bots = {inst["evidence"].get("bot") for inst in ai["ai_bot_access_failed"]["instances"]}
    assert "GPTBot" in failed_bots
    # ClaudeBot first returned 429, then 200 on the single retry: no finding.
    assert "ClaudeBot" not in failed_bots
    assert local_site.counts.get("claude") == 2
    assert "ai_llms_txt_missing" in ai
    assert modules["security"]["status"] == "completed"
    assert any(f["rule_id"] == "sec_https_missing" for f in modules["security"]["findings"])

    html_output = (out_dir / "report.html").read_text(encoding="utf-8")
    assert "OpenWebQuality" in html_output
    assert "AI Search Readiness is not AI visibility" in html_output
    assert "NOT SCORED" in html_output
    assert "Not run" in html_output


def test_cli_blocks_private_target_without_allow_private(local_site, tmp_path, capsys):
    out_dir = tmp_path / "blocked"
    code, _out, err = _run_cli(["audit", local_site.base_url + "/", "--output", str(out_dir), "--delay", "0"], capsys)
    assert code == 1
    assert "rejected" in err.lower()
    assert not out_dir.exists()
    assert local_site.requests == []


def test_cli_gate_fails_on_high_and_passes_on_critical(local_site, tmp_path, capsys):
    code, out, err = _run_cli(
        ["audit", local_site.base_url + "/", "--allow-private", "--delay", "0", "--render", "off",
         "--lighthouse", "off", "--fail-on", "high", "--output", str(tmp_path / "high")],
        capsys,
    )
    assert code == 2, err
    assert "Gate failed" in out

    code, out, err = _run_cli(
        ["audit", local_site.base_url + "/", "--allow-private", "--delay", "0", "--render", "off",
         "--lighthouse", "off", "--fail-on", "critical", "--output", str(tmp_path / "critical")],
        capsys,
    )
    assert code == 0, err
    assert "Gate passed" in out


def test_cli_compare_flags_new_findings(local_site, tmp_path, capsys):
    base_dir = tmp_path / "baseline"
    code, _out, err = _run_cli(
        ["audit", local_site.base_url + "/", "--allow-private", "--delay", "0", "--render", "off",
         "--lighthouse", "off", "--format", "json", "--output", str(base_dir)],
        capsys,
    )
    assert code == 0, err
    baseline = json.loads((base_dir / "report.json").read_text(encoding="utf-8"))
    # Remove the high broken-links finding from the baseline to simulate a new regression.
    for module in baseline["modules"]:
        if module["module"] == "technical_seo":
            module["findings"] = [f for f in module["findings"] if f["rule_id"] != "seo_broken_internal_links"]
    baseline_path = tmp_path / "baseline_without_broken_links.json"
    baseline_path.write_text(json.dumps(baseline), encoding="utf-8")

    current_dir = tmp_path / "current"
    code, out, err = _run_cli(
        ["audit", local_site.base_url + "/", "--allow-private", "--delay", "0", "--render", "off",
         "--lighthouse", "off", "--compare", str(baseline_path), "--fail-on", "high",
         "--output", str(current_dir)],
        capsys,
    )
    assert code == 2, err
    assert "Comparison:" in out
    current = json.loads((current_dir / "report.json").read_text(encoding="utf-8"))
    comparison = current["comparison"]
    assert comparison is not None
    assert any(item["rule_id"] == "seo_broken_internal_links" for item in comparison["new_findings"])
    assert comparison["baseline_target"] == baseline["target"]


def test_cli_rejects_invalid_options(local_site, tmp_path, capsys):
    code, _out, err = _run_cli(["audit", local_site.base_url, "--max-pages", "99", "--allow-private"], capsys)
    assert code == 1
    assert "max_pages" in err

    code, _out, err = _run_cli(
        ["audit", local_site.base_url, "--allow-private", "--format", "pdf", "--delay", "0"], capsys
    )
    assert code == 1
    assert "Unsupported format" in err

    code, _out, err = _run_cli(
        ["audit", local_site.base_url, "--allow-private", "--delay", "0", "--compare", str(tmp_path / "missing.json")],
        capsys,
    )
    assert code == 1
    assert "Baseline file not found" in err

    code, _out, err = _run_cli(
        ["audit", local_site.base_url, "--allow-private", "--lighthouse-runs", "9"], capsys
    )
    assert code == 1
    assert "lighthouse_runs" in err


def test_cli_writes_sarif_report(local_site, tmp_path, capsys):
    out_dir = tmp_path / "sarif"
    code, out, err = _run_cli(
        ["audit", local_site.base_url + "/", "--allow-private", "--delay", "0", "--render", "off",
         "--lighthouse", "off", "--format", "sarif", "--output", str(out_dir)],
        capsys,
    )
    assert code == 0, err
    sarif_path = out_dir / "report.sarif"
    assert sarif_path.exists()
    assert "report.sarif" in out
    sarif = json.loads(sarif_path.read_text(encoding="utf-8"))
    assert sarif["version"] == "2.1.0"
    run = sarif["runs"][0]
    assert run["tool"]["driver"]["name"] == "OpenWebQuality"
    rule_ids = {item["ruleId"] for item in run["results"]}
    assert "seo_broken_internal_links" in rule_ids
    failed = next(item for item in run["results"] if item["ruleId"] == "ai_bot_access_failed")
    assert failed["level"] == "error"  # GPTBot returned 403 in the fixture -> high severity
    assert failed["properties"]["severity"] == "high"
    info = next(item for item in run["results"] if item["ruleId"] == "ai_llms_txt_missing")
    assert info["level"] == "note"
    assert info["properties"]["severity"] == "info"


def test_crawler_max_pages_one_only_fetches_homepage(local_site, tmp_path, capsys):
    out_dir = tmp_path / "one"
    code, _out, err = _run_cli(
        ["audit", local_site.base_url + "/", "--allow-private", "--delay", "0", "--render", "off",
         "--lighthouse", "off", "--max-pages", "1", "--check-links", "2", "--output", str(out_dir)],
        capsys,
    )
    assert code == 0, err
    report = json.loads((out_dir / "report.json").read_text(encoding="utf-8"))
    assert len(report["pages"]) == 1
    technical = next(m for m in report["modules"] if m["module"] == "technical_seo")
    # With max-pages 1 the crawler still verifies bounded internal links.
    assert any(f["rule_id"] == "seo_broken_internal_links" for f in technical["findings"])
    requested_paths = [path for path, _ua in local_site.requests]
    assert "/private" not in requested_paths


def test_cli_probes_og_image_for_social_module(local_site, tmp_path, capsys):
    base = local_site.base_url
    local_site.set_route(
        "/",
        200,
        f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
        <title>Local Test Site | Quality Fixture</title>
        <meta name="description" content="A local fixture page used to test the social module probe.">
        <link rel="canonical" href="{base}/">
        <meta property="og:title" content="Local Test Site">
        <meta property="og:description" content="Local fixture share description.">
        <meta property="og:type" content="website">
        <meta property="og:url" content="{base}/">
        <meta property="og:locale" content="en_US">
        <meta property="og:image" content="{base}/og.png">
        <meta property="og:image:width" content="1200">
        <meta property="og:image:height" content="630">
        <meta name="twitter:card" content="summary_large_image">
        </head><body><h1>Local fixture homepage</h1>
        <p>Enough visible text for the audit checks to treat this as a real page
        while the crawler probes the declared share image exactly once.</p>
        </body></html>""",
    )
    local_site.set_route("/og.png", 200, "fake-png-bytes", {"Content-Type": "image/png"})
    out_dir = tmp_path / "social"
    code, _out, err = _run_cli(
        [
            "audit", base + "/", "--allow-private", "--delay", "0",
            "--render", "off", "--lighthouse", "off", "--max-pages", "1",
            "--format", "json", "--output", str(out_dir),
        ],
        capsys,
    )
    assert code == 0, err
    report = json.loads((out_dir / "report.json").read_text(encoding="utf-8"))
    modules = {item["module"]: item for item in report["modules"]}
    assert modules["social_meta"]["status"] == "completed"
    social_rules = {f["rule_id"] for f in modules["social_meta"]["findings"]}
    assert "social_og_image_unreachable" not in social_rules
    assert "social_og_image_heavy" not in social_rules
    assert "social_og_missing" not in social_rules
    requested_paths = [path for path, _ua in local_site.requests]
    assert requested_paths.count("/og.png") == 1
