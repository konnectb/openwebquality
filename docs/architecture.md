# Architecture

## Pipeline

```text
CLI (audit)
  -> URL validation (scheme, credentials, port, DNS, private IP blocks)
  -> robots.txt fetch + parse
  -> bounded same-origin crawl (GET only, max-pages <= 25, delay, redirect validation)
  -> extra probes:
       - llms.txt
       - sitemap (robots.txt first, then /sitemap.xml)
       - one live probe per AI bot user agent (one retry on 429/502/503/504)
       - bounded internal link checks
       - main page og:image probe (reachability + byte weight, SSRF-validated)
       - optional Playwright render
       - optional axe-core scan
       - optional Lighthouse mobile audit
  -> pure check modules (no network inside):
       technical_seo, ai_readiness, structured_data, social_meta, accessibility,
       performance, security
  -> scoring (completed modules only) + optional baseline comparison
  -> reports: report.json, report.html, report.md (optional report.sarif)
```

## Package layout

```text
src/openwebquality/
  cli.py            Argument parsing, output writing, exit codes
  audit.py          Orchestrates crawl + modules + overall score + comparison
  config.py         AuditOptions, AI bot user agents, asset extensions
  security.py       URL normalization, validation, SSRF blocks
  robots.py         robots.txt parser (groups, wildcards, Allow/Disallow)
  models.py         Findings, ModuleResult, OverallResult, AuditReport, RobotsRules
  scoring.py        Deterministic penalties, overall score, comparison, gates
  crawler.py        HttpClient, rate limiter, crawler, extra probes, optional tools
  tools.py          Adapters for Node helpers; returns NOT_RUN when unavailable
  checks/           Seven check modules and shared FindingCollector
  report/           JSON, Markdown, SARIF 2.1.0 and self-contained HTML renderers
  templates/        report.css (embedded into the HTML report)
node/
  render.mjs        Playwright render with request guard
  axe.mjs           Playwright + axe-core
  lighthouse.mjs    Lighthouse programmatic run using Playwright Chromium
tests/              pytest suite with local fixtures and loopback HTTP server
```

## Security model

### SSRF protection

`validate_url` enforces, by default:

- Only `http` and `https` schemes.
- No credentials in URLs (`user:pass@host`).
- Only ports 80 and 443.
- Rejects `localhost`, `*.local` and literal private, loopback, link-local, multicast, reserved, unspecified and CGNAT addresses.
- Resolves every hostname and rejects it if **any** resolved address is non-public.
- Results are cached per audit to reduce DNS lookups.

Every redirect hop is validated before it is requested (redirects are followed manually, maximum 5). Discovered links, robots.txt, sitemap, llms.txt, bot probes, link checks, rendered final URLs and Lighthouse final URLs all pass through the same validation.

`--allow-private` disables the private-network blocks and port restriction. It exists only for local tests and fixtures. Never use it with untrusted URLs.

Residual risk: DNS rebinding between validation and connection is not fully eliminated in this MVP because the HTTP client resolves the hostname again. Use a network egress policy when auditing hostile targets. Browser helpers block non-http(s) protocols and obvious private host literals through a Playwright route guard, and the final rendered URL is validated again in Python.

### Request limits

- Read-only `GET` requests. No POST, authentication, form submission or exploit checks.
- Maximum pages: 1–25.
- Maximum response size: 2 MB for pages and the og:image probe, smaller caps for robots.txt, sitemap, llms.txt, bot probes and link checks. Truncation is recorded.
- Per-target minimum delay (`--delay`, default 0.5 s) through a shared rate limiter.
- Redirect limit: 5.
- Internal link checks: bounded by `--check-links` (0–50, default 10).
- Optional tool timeouts: render and axe use request timeout + 45 s; Lighthouse 150 s per run (up to 5 sequential runs with `--lighthouse-runs`).

### Optional Node tools

`tools.py` locates `node/` and `node_modules/` relative to the project root. When the package is installed outside the source tree, set `OPENWEBQUALITY_HOME` (used by `action.yml`) or `OPENWEBQUALITY_NODE_MODULES`. Missing dependencies return `{"status": "not_run", "reason": ...}`; callers mark the corresponding check not run.

The HTML report embeds CSS only, has no scripts, and escapes every dynamic value (URLs, page evidence, messages, fixes, references) with `html.escape`. Reference links are limited to `http://` and `https://`.

## Extending rules

Each check module receives the immutable `CrawlResult` and `AuditOptions` and returns a `ModuleResult` through `finalize_module`. Add rules with `FindingCollector.add`:

```python
collector.add(
    "seo_example_rule",
    "medium",
    "Short title",
    "Why it matters.",
    "How to fix it.",
    page.final_url,
    {"observed": "value"},
)
```

Requirements for new rules:

1. Deterministic and evidence-based (URL, status, snippet, hash, header or selector).
2. Stable rule ID documented in `docs/rules.md`.
3. Tests covering pass and fail cases with local fixtures only.
4. No LLM calls, no paid APIs and no network access inside check modules.
5. If a check can fail to run, increment `checks_total` but not `checks_run`, add a `NOT_RUN` note with the reason, and never invent a score.

## Test strategy

- `tests/test_security.py`: URL validation, SSRF blocks, redirects, truncation, rate limiter.
- `tests/test_robots.py`: parser groups, precedence, wildcards, sitemap.
- `tests/test_checks.py`: each module against good and broken HTML fixtures.
- `tests/test_scoring_report.py`: NOT_RUN/partial handling, weights, comparison, threshold, HTML escaping.
- `tests/test_tools.py`: mocked Lighthouse multi-run adapter (collects scores, tolerates partial failures, returns NOT_RUN when all runs fail).
- `tests/test_crawler_cli.py`: loopback HTTP server for multi-page crawl, robots respect, bot probes with one transient 429 retry, internal links, gate exit codes, baseline comparison and SARIF output.

Tests never call external networks. Optional Node tools are tested through adapters returning NOT_RUN in unit tests and verified manually against a real site in the maintainers' release evidence.

## Known limitations

- Performance defaults to a single Lighthouse run on the main page; use `--lighthouse-runs N` (1–5) for median values. Lab results still vary between runs.
- axe-core runs on the main page in a desktop viewport only.
- Static accessibility rules are heuristic; they do not replace a full WCAG audit.
- Live bot probes depend on CDN/WAF behavior and can receive transient 429 responses. HTTP 429 is reported as medium severity and is explicitly not proof of permanent blocking.
- The audit fetches one origin (the target's origin). Cross-origin hreflang reciprocity beyond crawled pages is not verified.
- JavaScript rendering is compared for the main page only.
- No config file in v0.1.0; use CLI flags. SARIF locations point to audited URLs and are not mapped to repository source files.
