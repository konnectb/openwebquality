# Open-source value and maintenance

OpenWebQuality is a local-first audit tool for small and medium websites. It helps owners, developers and agencies find technical problems, verify AI-search readiness, and keep quality from dropping without accounts, paid APIs or cloud services.

## What is different

- **Evidence first:** every finding has a stable rule ID, affected URLs, JSON evidence, a concrete fix and a clear severity. The report is useful without trusting a black-box score.
- **Honest coverage:** modules report `COMPLETED`, `PARTIAL` or `NOT_RUN`. Modules that did not run never add points to the overall score. This separates "no issue found" from "check did not run".
- **AI Search Readiness, not AI visibility:** the tool checks whether AI crawlers can access, parse and quote content (robots rules per bot, live read-only probes, served vs rendered HTML, optional `llms.txt`). It does not claim to measure citations or rankings in AI answers.
- **Composes established tools:** Lighthouse for performance, Playwright for rendering and axe-core for accessibility. OpenWebQuality connects their results through one scoring model, comparison gate and report.
- **Developer-friendly outputs:** HTML for people, JSON for automation, Markdown for docs and SARIF 2.1.0 for developer tools. `--compare` and `--fail-on` turn audits into a quality gate.
- **Reproducible performance:** `--lighthouse-runs N` reports medians for score and core metrics, records every score and marks partial coverage when runs fail.

## Who benefits

- **Small business owners and local agencies:** one read-only pass over technical SEO, structured data, accessibility, performance, basic security headers and AI crawler readiness, without a paid subscription.
- **Developers and maintainers:** deterministic checks, stable rule IDs, SARIF output, JSON schema `1.0`, local tests and a baseline gate that fits pull-request workflows.
- **Researchers and educators:** transparent rules, documented scoring, fixtures and clear limits make it easy to inspect how each score is produced.

## Reproducibility

- Tests run offline with local HTML fixtures and a loopback HTTP server.
- Reports include the tool version, schema version, UTC timestamp, URLs, HTTP status, byte sizes and content hashes.
- The scoring model, rule catalog and coverage rules are documented in `docs/scoring.md` and `docs/rules.md`.
- Optional Node tools are version-pinned and degrade to `NOT_RUN` when unavailable.

## Maintenance

- Small, focused modules with pure check functions and thin network adapters keep changes easy to review.
- Local verification: `ruff check src tests`, `pytest`, Node syntax checks and package build.
- CI runs on GitHub Actions (`.github/workflows/ci.yml`) for pushes and pull requests.
- Releases follow Semantic Versioning and Keep a Changelog. Changes to JSON shape require a schema version bump.
- Dependencies are free and open source; license notes are in `THIRD_PARTY_NOTICES.md`.

## How to contribute

- Add evidence-based checks with local fixtures and documented rule IDs.
- Improve accessibility, structured data, locale-aware SEO and report clarity.
- Add tests, docs and examples that do not need external services.
- Report reproducible bugs with a minimal HTML fixture.
- Report security issues privately as described in `SECURITY.md`.

## Limits and honesty

- This is a v0.1.0 tool. Lighthouse and axe-core run on the main page only; Basic Security is a configuration review; live bot probes depend on CDN/WAF behavior.
- OpenWebQuality does not measure AI visibility, and it does not replace manual accessibility audits or penetration tests.
- Project adoption metrics (users, stars, downloads, external contributions) are not claimed until they are observed and recorded from real sources.
