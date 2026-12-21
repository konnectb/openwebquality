"""Tool adapter tests with mocked subprocess payloads (no network)."""

from __future__ import annotations

from openwebquality import tools
from openwebquality.config import AuditOptions


def _fake_env(monkeypatch, tmp_path):
    (tmp_path / "node_modules" / "playwright").mkdir(parents=True)
    monkeypatch.setattr(tools, "_dependency_reason", lambda *args, **kwargs: None)
    monkeypatch.setattr(tools, "_node_modules", lambda: tmp_path / "node_modules")
    monkeypatch.setattr(tools, "validate_url", lambda url, allow_private=False: None)


def test_run_lighthouse_collects_runs_and_errors(monkeypatch, tmp_path):
    _fake_env(monkeypatch, tmp_path)
    payloads = [
        {"ok": True, "finalUrl": "https://example.com/", "performanceScore": 80,
         "audits": {"lcp": {"numericValue": 2100}}},
        {"ok": True, "finalUrl": "https://example.com/", "performanceScore": 100,
         "audits": {"lcp": {"numericValue": 1900}}},
        {"ok": False, "error": "Tool timed out after 150 seconds."},
    ]
    calls = []

    def fake_run_json(script, args, **kwargs):
        calls.append((script, args))
        return payloads[len(calls) - 1]

    monkeypatch.setattr(tools, "_run_json", fake_run_json)
    result = tools.run_lighthouse("https://example.com/", AuditOptions(lighthouse_runs=3))
    assert len(calls) == 3
    assert all(script == "lighthouse.mjs" for script, _args in calls)
    assert result["status"] == "ok"
    assert result["requested_runs"] == 3
    assert result["successful_runs"] == 2
    assert result["scores"] == [80, 100]
    assert len(result["runs"]) == 2
    assert result["errors"] == ["Run 3: Tool timed out after 150 seconds."]
    assert result["final_url"] == "https://example.com/"


def test_run_lighthouse_all_failed_is_not_run(monkeypatch, tmp_path):
    _fake_env(monkeypatch, tmp_path)
    monkeypatch.setattr(tools, "_run_json", lambda *args, **kwargs: {"ok": False, "error": "boom"})
    result = tools.run_lighthouse("https://example.com/", AuditOptions(lighthouse_runs=2))
    assert result["status"] == "not_run"
    assert result["requested_runs"] == 2
    assert result["successful_runs"] == 0
    assert result["runs"] == []
    assert "boom" in result["reason"]
