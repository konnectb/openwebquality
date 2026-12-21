# Technical handoff

Last updated: 2026-12-21. Applies to OpenWebQuality `0.1.0`.

## Session start rule

1. Start every session from this repository's directory and confirm the Git root, branch and remotes.
2. Read this file (the latest technical handoff), `AGENTS.md`, `README.md`, `CONTRIBUTING.md` and `SECURITY.md`.
3. Do not assume a remote, tag, release or CI run exists. Verify current state before changing anything.
4. Publication, commits, pushes and releases need explicit maintainer approval.

## Current state

- Version: `0.1.0` (MIT License). Python 3.12+; Node.js 20+ only for optional browser tools.
- Verified locally: `ruff check src tests` clean; `pytest` → 77 passed; `node --check node/*.mjs` OK; Python wheel builds; `action.yml` and `.github/workflows/ci.yml` parse as YAML; clean-environment install and real CLI audit pass.
- Public repository: `https://github.com/konnectb/openwebquality` (branch `main`, MIT License, remote `origin`).
- Release: [`v0.1.0`](https://github.com/konnectb/openwebquality/releases/tag/v0.1.0) is published on tag `v0.1.0`, which points to commit `d32b4acbbe11b6805dd6910f722c0f85cee106ff`. That commit passed CI run [50890259134](https://github.com/konnectb/openwebquality/actions/runs/50890259134) (success). CI runs on pushes and pull requests.
- Verified remotely: anonymous repository access returns HTTP 200; the release wheel installs and runs in a clean environment; the composite action passed from an independent consumer workflow using `konnectb/openwebquality@v0.1.0`.
- Public documentation site: `https://konnectb.github.io/openwebquality/` deployed from `site/` by `.github/workflows/pages.yml` with GitHub Pages Actions artifacts. The site includes a real `example.com` demo report (`site/demo/report.html`, JSON, Markdown and SARIF), installation steps, six dimensions, docs links, beta guide and MIT license information.
- Installation paths: the release wheel runs static checks; full coverage (Playwright render, axe-core, Lighthouse) needs a source checkout with Node.js 20+ and `npm install && npx playwright install chromium`.
- Beta program: `docs/beta.md` plus issue form `.github/ISSUE_TEMPLATE/beta_feedback.yml`; issue chooser links to docs, beta guide and private vulnerability reporting.
- PyPI, npm and case-study publication: `NOT_RUN`. Case-study drafts and private audit evidence stay outside this repository until approved. Never copy private data, secrets or customer information into this repository.

## Implemented in 0.1.0

- CLI `openwebquality audit <url>` with bounded same-origin crawling (1–25 pages), delay, timeout and internal link checks.
- Six check modules: Technical SEO, AI Search Readiness, Structured Data, Accessibility, Performance and Basic Security.
- Strict scoring: fixed severity penalties, module weights, and overall score based on completed modules only. `not_run` and `partial` modules never add points.
- AI Search Readiness is separated from AI visibility. It checks crawler access, live bot probes, rendered vs served content and optional `llms.txt`. HTTP 429 on a bot probe is medium severity and is not proof of permanent blocking.
- SSRF protection on every URL and redirect hop; read-only GET requests; request limits; DNS rebinding remains a known residual risk.
- Reports: self-contained HTML (embedded CSS, no JavaScript, escaped evidence), JSON schema `1.0`, Markdown, and SARIF 2.1.0 (`--format sarif`).
- Baseline comparison (`--compare`) and regression gate (`--fail-on`).
- Optional Node tools: Playwright `1.62.1`, axe-core `4.14.1`, Lighthouse `13.9.0`; they degrade to `NOT_RUN` when missing.
- Median Lighthouse option: `--lighthouse-runs N` (1–5) runs sequentially and reports medians for score, LCP, CLS, TBT and page weight. Failed runs mark Performance `partial`.
- GitHub Action (`action.yml`) with `formats` and `lighthouse-runs` inputs; CI workflow; issue forms and PR template; license notice (`THIRD_PARTY_NOTICES.md`).

## Architecture summary

```text
CLI -> URL/SSRF validation -> robots.txt -> bounded crawl + probes
    -> pure check modules over CrawlResult -> scoring + comparison
    -> report.json / report.html / report.md / report.sarif
```

- Network access lives in `crawler.py` and the Node adapters in `tools.py` / `node/`.
- Check modules in `src/openwebquality/checks/` are pure and testable without network.
- Report renderers live in `src/openwebquality/report/render.py`; CSS is embedded from `templates/report.css`.
- Tests use local fixtures and a loopback HTTP server; they never call external networks.

## Verify locally

```bash
python -m venv .venv
pip install -e ".[dev]"
ruff check src tests
pytest
node --check node/render.mjs && node --check node/axe.mjs && node --check node/lighthouse.mjs
python -m build
openwebquality --version
```

Read-only audit example with median Lighthouse and SARIF:

```bash
openwebquality audit https://example.com \
  --max-pages 1 --delay 0.5 --timeout 20 \
  --lighthouse-runs 3 --format html,json,md,sarif --output reports
```

## Known limitations

- Lighthouse uses lab data on the main page only; median runs reduce but do not remove variance.
- axe-core runs on the main page in a desktop viewport only; static accessibility checks are heuristic.
- Basic Security is a header/configuration review, not a penetration test.
- DNS rebinding between validation and connection is not fully eliminated; use an egress policy for hostile targets.
- SARIF locations point to audited URLs and are not mapped to repository source files.
- No config file yet; use CLI flags.

## Next steps

1. Maintainers: monitor CI and Pages deployments, triage beta feedback and bug reports, and keep rules and docs evidence-based.
2. Publish a read-only case study only after the text is approved. Never invent stars, users, downloads or contribution metrics.
3. Candidate improvements: configurable rule severity/thresholds, more locale-aware checks, expanded axe-core viewports, SARIF upload guidance and broader tests.
4. Keep the project independent: no LLM calls, paid APIs, telemetry or mandatory accounts.

## Release checklist

- [x] Confirm MIT license, `THIRD_PARTY_NOTICES.md` and repository metadata.
- [x] Run secret/private-data scan and verify `.gitignore` excludes `.venv`, `node_modules`, reports, build output and env files.
- [x] Create the public repository (never the private commercial repository).
- [x] Commit and push `main`; verify the CI workflow result on GitHub.
- [x] Create tag and GitHub release `v0.1.0`; verify the built artifact.
- [x] Set repository description and topics; enable private vulnerability reporting.
- [x] Publish the documentation site on GitHub Pages and add the beta feedback form.
- [ ] Publish the case study only with approved wording.
