# Changelog

All notable changes to OpenWebQuality are documented here. Format follows Keep a Changelog and Semantic Versioning.

## [Unreleased]

## [0.2.0] — 2026-12-23

### Added

- Entity identity checks in Social / Meta (Phase 1): per-platform profile URL
  validators for Facebook, Instagram, TikTok, YouTube, WhatsApp, Google Maps,
  LinkedIn and X; owner-declared profiles via `--profiles owq.toml` or repeatable
  `--profile platform=url`; triangulation of declared vs visible vs schema
  `sameAs` (mismatch, not-connected, undeclared), handle consistency, business
  name/logo and favicon checks. Profiles are never fetched or scraped.
- Social / Meta check module (seventh dimension, weight 12%; other module weights
  rebalanced to keep the total at 100%): Open Graph completeness, `og:url`,
  `og:locale` format/language agreement, `og:locale:alternate` coverage on
  multilingual pages, declared `og:image` dimensions, one bounded SSRF-validated
  `og:image` probe for reachability and byte weight, Twitter/X card and
  `twitter:site`, `fb:app_id`, and schema `sameAs` versus visible social profile
  links. Optional identity tags are `info` recommendations and never reduce a score.

### Fixed

- `sec_csp_weak` now parses CSP directives (honoring `default-src` fallback)
  instead of substring-matching the whole header: `unsafe-inline`/`unsafe-eval`
  effective for scripts stays `low`, while `unsafe-inline` effective only for
  styles (e.g. `style-src 'unsafe-inline'` alongside a nonce/`strict-dynamic`
  `script-src`) is `info` and no longer reduces the security score.
- Hreflang (and canonical) attribute lookup is now case-insensitive, so served
  markup with camelCase attribute names such as Next.js `hrefLang` is recognized
  regardless of parser casing behavior, with regression tests.

- GitHub Pages documentation site (`site/`) with product overview, six audit dimensions, real example.com demo report, installation guide, docs, contribution and MIT license sections; deployed by `.github/workflows/pages.yml`.
- Beta program guide (`docs/beta.md`) and structured beta feedback issue form.
- README quick start with release-wheel and source-install options, optional Node tool notes, troubleshooting and links to the live site and demo.

### Documentation

- Issue chooser links to the documentation site, beta guide and private vulnerability reporting.
- HANDOFF updated with the public documentation site and beta program.

## [0.1.0] — 2026-12-21

### Added

- `openwebquality audit <url>` Python CLI with bounded same-origin crawling (1–25 pages), per-target delay, request timeout and internal link checks.
- SSRF protection for URLs and every redirect hop: scheme, credentials, port and private/loopback/link-local/reserved IP validation.
- Six check modules: Technical SEO, AI Search Readiness, Structured Data, Accessibility, Performance and Basic Security (60 documented rule IDs plus dynamic axe-core rules).
- AI Search Readiness: robots.txt rules per AI bot, live probes with real bot user agents (one polite retry on transient 429/502/503/504), served vs JavaScript-rendered content comparison, content extractability and optional `llms.txt`.
- Optional Node helpers: Playwright `1.62.1` render, axe-core `4.14.1` scan, Lighthouse `13.9.0` mobile audit, with graceful `NOT_RUN` reporting when unavailable.
- Deterministic scoring with penalties, module weights, explicit coverage, and exclusion of partial/not-run modules from the overall score.
- Baseline comparison (`--compare`) with new, resolved, worsened and improved findings, score delta and regression gate (`--fail-on`).
- Self-contained HTML report with embedded CSS, escaped evidence, severity badges, status badges and accessible print styles; JSON schema `1.0`; Markdown report.
- SARIF 2.1.0 report (`--format sarif`, `report.sarif`) with level mapping (critical/high → error, medium → warning, low/info → note), rule metadata, locations and run properties.
- `--lighthouse-runs N` (1–5): sequential Lighthouse runs with median performance score, LCP, CLS, TBT and page weight; partial coverage when some runs fail.
- GitHub Action (`action.yml`) with `formats` and `lighthouse-runs` inputs; CI workflow (ruff, pytest, Node syntax check, package build, CLI smoke test).
- GitHub issue forms, pull request template, third-party license notice and public technical handoff (`HANDOFF.md`).
- English documentation: README, rule catalog, scoring, architecture, open-source value, contributing, code of conduct, security policy.
- Test suite with local HTML fixtures and loopback HTTP server (77 tests; no external network needed).

### Known limitations

- Performance defaults to a single Lighthouse run on the main page; use `--lighthouse-runs 3` for median lab values. Lab results still vary between runs.
- axe-core scan on the main page in a desktop viewport only.
- No config file yet; SARIF locations point to audited URLs, not repository source files.
- PyPI and npm publication are not part of v0.1.0; the read-only case study is not published.
