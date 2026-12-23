# OpenWebQuality

**Reproducible, evidence-backed web quality and AI-search readiness audits for small and medium websites.**

One command checks seven dimensions, records evidence for every finding, and fails the build when quality drops.

> **Status:** `v0.1.0` (December 2026) public beta. Public repository: [konnectb/openwebquality](https://github.com/konnectb/openwebquality). Documentation site and live demo: [konnectb.github.io/openwebquality](https://konnectb.github.io/openwebquality/). Release [`v0.1.0`](https://github.com/konnectb/openwebquality/releases/tag/v0.1.0) is available on GitHub. Local lint, 77 tests, Node syntax checks and package build pass. CI passed on the release commit; see the Actions tab and [HANDOFF.md](HANDOFF.md).

## Why OpenWebQuality

- **One report, seven dimensions:** Technical SEO, AI Search Readiness, Structured Data, Social / Meta, Accessibility, Performance and Basic Security.
- **Evidence first:** every finding includes affected URLs, HTTP or HTML evidence, a concrete fix, and a stable rule ID.
- **Honest coverage:** modules report `COMPLETED`, `PARTIAL` or `NOT_RUN`. Partial and not-run modules never add points and are excluded from the overall score.
- **AI readiness is checked as served:** robots.txt rules per AI bot, live probes with real bot user agents, server-rendered vs JavaScript-rendered content, quotable content structure and optional `llms.txt`.
- **Regression gate:** compare against a previous report and exit non-zero on new or worsened findings.
- **Developer-friendly outputs:** HTML, JSON, Markdown and SARIF 2.1.0. A median-of-runs option (`--lighthouse-runs`) reduces Lighthouse variance.
- **Composes existing open source tools:** Lighthouse for performance, Playwright for rendering, axe-core for accessibility. It does not reinvent them.
- **Local and free:** no account, no server, no database, no LLM calls, no paid APIs. Reports are static HTML, JSON and Markdown files.

### AI Search Readiness is not AI visibility

OpenWebQuality measures **readiness**: whether AI crawlers can fetch, parse and quote your content. It does **not** measure citations, rankings, mentions or how often AI answers reference your site. Real AI visibility requires a separate observation method with a defined prompt set, and it is out of scope for this MVP.

## Quick start

Requirements: Python 3.12+. Node.js 20+ is optional for browser-based checks (Playwright render, axe-core and Lighthouse).

### Option A — Release wheel (fast static audit)

Install the published wheel in a virtual environment. No clone and no Node.js are required.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install "https://github.com/konnectb/openwebquality/releases/download/v0.1.0/openwebquality-0.1.0-py3-none-any.whl"
openwebquality audit https://example.com --output reports
```

With the wheel alone, static checks run. The optional Node helpers live in the repository checkout, so rendering, axe-core and Lighthouse report `NOT_RUN`, their modules report `PARTIAL` or `NOT_RUN`, and they are excluded from the overall score. Use Option B for full coverage.

### Option B — Clone from source (full coverage)

```bash
git clone https://github.com/konnectb/openwebquality.git
cd openwebquality
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"
npm install
npx playwright install chromium
openwebquality audit https://example.com --max-pages 1 --delay 0.5 \
  --lighthouse-runs 3 --format html,json,md,sarif --output reports
```

`pip install -e ".[dev]"` installs the test tools; use `pip install -e .` for the CLI without dev dependencies. The editable install keeps the Node helper scripts resolvable from the checkout. For a non-editable install, point `OPENWEBQUALITY_HOME` to the checkout path and `OPENWEBQUALITY_NODE_MODULES` to its `node_modules` directory if needed.

Without Node.js, static checks still run. Rendering, axe-core and Lighthouse report `NOT_RUN`, their modules report `PARTIAL` or `NOT_RUN`, and they are excluded from the overall score.

Run the tests from the cloned checkout:

```bash
pytest -q
ruff check src tests
```

A real audit is published as HTML, JSON, Markdown and SARIF: [example.com demo report](https://konnectb.github.io/openwebquality/demo/report.html). See [docs/beta.md](docs/beta.md) for beta testing steps and [Troubleshooting](#troubleshooting).

## CLI reference

```text
openwebquality audit <url> [options]

--max-pages N           Same-origin pages to crawl, 1–25 (default 1)
--format LIST           html,json,md,sarif (default html,json,md)
--output DIR            Output directory (default ./reports)
--compare FILE          Compare with a previous report.json
--fail-on LEVEL         critical|high|medium|low|info|none (default none)
--timeout SECONDS       Per-request timeout (default 15)
--delay SECONDS         Minimum delay between requests (default 0.5)
--check-links N         Internal links to verify, 0–50 (default 10)
--render MODE           auto|on|off: Playwright render + axe-core (default auto)
--lighthouse MODE       auto|on|off: local Lighthouse performance (default auto)
--lighthouse-runs N     Sequential Lighthouse runs; median values are used, 1–5 (default 1)
--owner-authorized      Allow paths disallowed by robots.txt (your own site only)
--allow-private         Allow loopback/private targets (local tests and fixtures only)
```

Exit codes:

- `0` success and no gate failure.
- `1` invalid options, rejected URL, unreachable target or write error.
- `2` gate failed (`--fail-on`) or new/worsened regression at or above the threshold.

### GitHub Action

```yaml
- name: OpenWebQuality audit
  uses: konnectb/openwebquality@v0.1.0
  with:
    url: https://example.com
    max-pages: "5"
    fail-on: high
    output-dir: openwebquality-report
    node-tools: "true"
```

The action installs the Python package and, when `node-tools` is `true`, Playwright Chromium, Lighthouse and axe-core. Upload `output-dir` with `actions/upload-artifact` if you want to keep the report.

## What gets checked

| Module | Examples | Tool |
| --- | --- | --- |
| Technical SEO | title, meta description, H1, canonical, hreflang, noindex, robots.txt, sitemap, broken internal links | HTTP + served HTML |
| AI Search Readiness | robots rules per AI bot, live bot probes, HTML vs rendered content, thin content, heading structure, `llms.txt` | HTTP + Playwright |
| Structured Data | JSON-LD presence, syntax, WebSite/Organization/business types, required fields, URL consistency | served HTML |
| Social / Meta | Open Graph completeness, og:url, og:locale + alternates for multilingual pages, og:image dimensions/reachability/weight, Twitter/X card, twitter:site, fb:app_id, entity triangulation of declared profiles (`--profiles owq.toml` / `--profile platform=url`) vs visible links vs schema sameAs for Facebook, Instagram, TikTok, YouTube, WhatsApp and Google Maps (shape/consistency only, profiles never fetched), handle consistency, schema name/logo, favicon | served HTML + one bounded og:image probe |
| Accessibility | `lang`, image alt, form labels, heading order, link names, iframe titles, axe-core rules | served HTML + axe-core |
| Performance | Lighthouse mobile score, LCP, CLS, TBT, page weight | local Lighthouse |
| Basic Security | HTTPS, HSTS, CSP, X-Content-Type-Options, Referrer-Policy, Permissions-Policy, frame protection, mixed content, cookie flags | HTTP headers + HTML |

Scope and limits:

- Lighthouse and axe-core run on the **main page only**; static checks cover all crawled pages.
- Performance uses **mobile Lighthouse lab data**. The default is one run; use `--lighthouse-runs 3` (or up to 5) to report median values for score, LCP, CLS, TBT and page weight. If some runs fail, the Performance module is marked `PARTIAL` and excluded from the overall score.
- Basic Security is a **configuration review**, not a vulnerability scan or penetration test.
- `llms.txt` is optional and is reported at `info` severity.

The complete rule catalog is in [docs/rules.md](docs/rules.md). Scoring and coverage rules are in [docs/scoring.md](docs/scoring.md). Security model is in [docs/architecture.md](docs/architecture.md) and [SECURITY.md](SECURITY.md).

## Scoring model (short version)

- Each module starts at 100 and subtracts a fixed penalty per unique failing rule: critical 30, high 18, medium 9, low 4, info 0.
- Module weights: Technical SEO 20%, AI Search Readiness 18%, Structured Data 10%, Social / Meta 12%, Accessibility 14%, Performance 16%, Basic Security 10%.
- Overall score = weighted average over **fully completed modules only**.
- Overall coverage = completed modules / 7. Partial and not-run modules are listed in the report and never contribute points.
- If no module completed, the overall score is `null` and the grade is `NOT RATED`.

## Reports

Example output: [live demo report for example.com](https://konnectb.github.io/openwebquality/demo/report.html) (with [JSON](https://konnectb.github.io/openwebquality/demo/report.json), [Markdown](https://konnectb.github.io/openwebquality/demo/report.md) and [SARIF](https://konnectb.github.io/openwebquality/demo/report.sarif)).

Each run writes `report.html`, `report.json` and `report.md`. Add `sarif` to `--format` (for example `--format html,json,md,sarif`) to also write `report.sarif`, a SARIF 2.1.0 file for developer tools. The HTML report is a single self-contained file with embedded CSS, no JavaScript and all untrusted evidence escaped. JSON uses `schema_version` `1.0` for automation and baseline comparison.

SARIF levels: `critical` and `high` map to `error`, `medium` maps to `warning`, and `low` and `info` map to `note`. The original severity stays in result properties. Result locations point to the audited URLs, not to source files in a repository.

The `--compare baseline.json` option adds new findings, resolved findings, worsened/improved severities and the score delta. New or worsened findings at or above `--fail-on` return exit code 2.

## Responsible auditing and security

- Read-only `GET` requests only. No form submissions, authentication or intrusion attempts.
- SSRF protection blocks non-public schemes, credentials in URLs, non-standard ports, localhost, private/link-local/reserved IPs and redirects to private targets. Every redirect hop and every extra URL is validated.
- Bounded response size, bounded crawl depth (`--max-pages` max 25), bounded link checks and a per-target request delay.
- Browser helpers use a route guard that blocks non-http(s) and obvious private hosts unless `--allow-private` is set for local fixtures.
- The audit bot identifies itself with an honest user agent. Only audit sites you own or are authorized to test.
- No secrets are required or stored.

## Beta and feedback

`v0.1.0` is an early public beta. Test it on a site you own or are authorized to audit, then open a [beta feedback issue](https://github.com/konnectb/openwebquality/issues/new?template=beta_feedback.yml) or a [bug report](https://github.com/konnectb/openwebquality/issues/new?template=bug_report.yml). Never include secrets, private customer data or personal paths. See [docs/beta.md](docs/beta.md) for simple steps, privacy rules, known limits and what to test. Security issues must follow [SECURITY.md](SECURITY.md), not a public issue.

## Troubleshooting

- **`openwebquality` is not recognized:** activate the virtual environment first (`.venv\Scripts\activate` on Windows, `source .venv/bin/activate` on macOS/Linux) or run `python -m openwebquality --version`.
- **Performance or Accessibility are `PARTIAL`/`NOT_RUN`:** the optional Node tools are missing or the browser is not installed. Use Option B and run `npm install` and `npx playwright install chromium`. The report lists the exact reason for each skipped check.
- **Lighthouse scores vary:** it uses lab data. Keep `--lighthouse-runs 3` (or up to 5); medians reduce variance but do not remove it.
- **Windows shell quoting:** use PowerShell or Git Bash quoting, or wrap the URL in double quotes.
- **Need test tooling:** install with `pip install -e ".[dev]"`, then run `pytest -q` and `ruff check src tests`.

## Development

See [CONTRIBUTING.md](CONTRIBUTING.md). The project composes:

- Python 3.12, `httpx`, `beautifulsoup4`
- Playwright `1.62.1` + Chromium (optional)
- axe-core `4.14.1` (optional)
- Lighthouse `13.9.0` (optional)
- pytest and ruff for development

## Roadmap

- v0.1.x: stabilize rules, documentation and tests.
- Next: configurable rule severity/thresholds, more locale-aware checks, expanded axe-core viewports and SARIF upload guidance.
- Later: publish a reproducible read-only case study after maintainer approval.

Project handoff and release status: [HANDOFF.md](HANDOFF.md). Community value and maintenance: [docs/open-source-value.md](docs/open-source-value.md).

## Built by Konnect

OpenWebQuality is developed by [Konnect Business Solutions](https://konnectb.com/), which uses it as its own diagnostic laboratory: Konnect audits konnectb.com with the same tool it offers clients. If your business is not showing up on Google, see how Konnect approaches [Google visibility and WhatsApp automation](https://konnectb.com/google-visibility) — en español: [¿No apareces en Google? Te podemos ayudar](https://konnectb.com/es/visibilidad-en-google).

## License

MIT © 2026 Konnect Business LLC. See [LICENSE](LICENSE).
