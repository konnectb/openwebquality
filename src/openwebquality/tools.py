"""Optional Node.js tool adapters: Playwright render, axe-core and Lighthouse.

If an optional tool or its Node dependencies are not installed, the adapter
returns ``{"status": "not_run", "reason": ...}``. Callers must report NOT_RUN or
partial coverage and must never award points to checks that did not execute.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

from .config import AuditOptions
from .security import SecurityError, validate_url


def project_root() -> Path:
    override = os.environ.get("OPENWEBQUALITY_HOME")
    if override:
        return Path(override).resolve()
    return Path(__file__).resolve().parents[2]


def _node_modules() -> Path:
    override = os.environ.get("OPENWEBQUALITY_NODE_MODULES")
    if override:
        return Path(override).resolve()
    return project_root() / "node_modules"


def _node_binary(node_bin: str = "node") -> str | None:
    return shutil.which(node_bin) or shutil.which(node_bin + ".exe")


def _dependency_reason(package: str, script: Path) -> str | None:
    if not script.exists():
        return f"Helper script not found: {script.name}."
    if not _node_binary():
        return "Node.js is not installed or not found on PATH."
    if not (_node_modules() / package).exists():
        return f"Optional Node dependency '{package}' is not installed (run: npm install)."
    return None


def _run_json(script_name: str, args: list[str], *, timeout: int, node_bin: str = "node") -> dict[str, Any]:
    script = project_root() / "node" / script_name
    binary = _node_binary(node_bin)
    if not binary:
        return {"ok": False, "error": "Node.js not found."}
    env = os.environ.copy()
    env.setdefault("NODE_PATH", str(_node_modules()))
    try:
        completed = subprocess.run(
            [binary, str(script), *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            env=env,
            cwd=str(project_root()),
        )
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": f"Tool timed out after {timeout} seconds."}
    except OSError as exc:
        return {"ok": False, "error": f"Could not start tool: {exc}"}
    lines = [line.strip() for line in (completed.stdout or "").splitlines() if line.strip().startswith("{")]
    if lines:
        try:
            payload = json.loads(lines[-1])
            if isinstance(payload, dict):
                return payload
        except json.JSONDecodeError:
            pass
    detail = (completed.stderr or completed.stdout or "").strip().splitlines()
    tail = detail[-1][:300] if detail else f"exit code {completed.returncode}"
    return {"ok": False, "error": f"Tool failed: {tail}"}


def run_render(url: str, options: AuditOptions, *, node_bin: str = "node") -> dict[str, Any]:
    reason = _dependency_reason("playwright", project_root() / "node" / "render.mjs")
    if reason:
        return {"status": "not_run", "reason": reason}
    payload = _run_json(
        "render.mjs",
        [url, "1" if options.allow_private else "0", str(int(options.timeout * 1000))],
        timeout=int(options.timeout) + 45,
        node_bin=node_bin,
    )
    if not payload.get("ok"):
        return {"status": "not_run", "reason": payload.get("error") or "Render failed."}
    final_url = payload.get("finalUrl") or url
    try:
        validate_url(final_url, allow_private=options.allow_private)
    except SecurityError as exc:
        return {"status": "not_run", "reason": f"Rendered URL blocked by SSRF policy: {exc}"}
    return {
        "status": "ok",
        "final_url": final_url,
        "title": payload.get("title") or "",
        "text": payload.get("text") or "",
        "html": payload.get("html") or "",
        "nav_error": payload.get("navError"),
    }


def run_axe(url: str, options: AuditOptions, *, node_bin: str = "node") -> dict[str, Any]:
    for package, script in (("playwright", project_root() / "node" / "axe.mjs"),
                            ("axe-core", project_root() / "node" / "axe.mjs")):
        reason = _dependency_reason(package, script)
        if reason:
            return {"status": "not_run", "reason": reason}
    payload = _run_json(
        "axe.mjs",
        [url, "1" if options.allow_private else "0", str(int(options.timeout * 1000))],
        timeout=int(options.timeout) + 45,
        node_bin=node_bin,
    )
    if not payload.get("ok"):
        return {"status": "not_run", "reason": payload.get("error") or "axe-core scan failed."}
    final_url = payload.get("finalUrl") or url
    try:
        validate_url(final_url, allow_private=options.allow_private)
    except SecurityError as exc:
        return {"status": "not_run", "reason": f"Axe URL blocked by SSRF policy: {exc}"}
    return {"status": "ok", "final_url": final_url, "violations": payload.get("violations") or []}


def run_lighthouse(url: str, options: AuditOptions, *, node_bin: str = "node") -> dict[str, Any]:
    """Run Lighthouse sequentially ``lighthouse_runs`` times.

    Every run is returned separately so the performance module can take a
    median and report honest partial coverage if some runs fail.
    """
    requested_runs = max(1, int(options.lighthouse_runs))
    reason = _dependency_reason("lighthouse", project_root() / "node" / "lighthouse.mjs")
    if reason:
        return {"status": "not_run", "reason": reason, "requested_runs": requested_runs,
                "successful_runs": 0, "scores": [], "runs": [], "errors": []}
    if not (_node_modules() / "playwright").exists():
        return {"status": "not_run", "reason": "Optional dependency 'playwright' is needed for the browser path.",
                "requested_runs": requested_runs, "successful_runs": 0, "scores": [], "runs": [], "errors": []}
    runs: list[dict[str, Any]] = []
    errors: list[str] = []
    for index in range(requested_runs):
        payload = _run_json(
            "lighthouse.mjs",
            [url],
            timeout=150,
            node_bin=node_bin,
        )
        if not payload.get("ok"):
            errors.append(f"Run {index + 1}: {payload.get('error') or 'Lighthouse failed.'}")
            continue
        final_url = payload.get("finalUrl") or url
        try:
            validate_url(final_url, allow_private=options.allow_private)
        except SecurityError as exc:
            errors.append(f"Run {index + 1}: final URL blocked by SSRF policy: {exc}")
            continue
        score = payload.get("performanceScore")
        runs.append({
            "final_url": final_url,
            "performance_score": score,
            "audits": payload.get("audits") or {},
        })
    if not runs:
        return {
            "status": "not_run",
            "reason": "; ".join(errors) or "Lighthouse failed.",
            "requested_runs": requested_runs,
            "successful_runs": 0,
            "scores": [],
            "runs": [],
            "errors": errors,
        }
    scores = [int(run["performance_score"]) for run in runs if isinstance(run.get("performance_score"), (int, float))]
    return {
        "status": "ok",
        "final_url": runs[-1].get("final_url") or url,
        "requested_runs": requested_runs,
        "successful_runs": len(runs),
        "scores": scores,
        "runs": runs,
        "errors": errors,
    }
