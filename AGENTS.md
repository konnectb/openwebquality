# AGENTS.md — OpenWebQuality repository rules

Last updated: 2026-12-18.

## Start of every session

1. Work from the `openwebquality` repository directory. Confirm the Git root, branch and remotes before running commands.
2. Read `HANDOFF.md` (latest technical handoff), `README.md`, `CONTRIBUTING.md` and `SECURITY.md`.
3. Verify the real repository state. Do not assume that a remote, commit, tag, release or CI run exists.
4. Never read or copy private commercial files or credentials into this repository.

## Permanent rules

- Keep all tests offline: use local fixtures or the loopback HTTP server. Never call external sites in tests.
- Keep check modules pure over `CrawlResult`. Network access belongs only in the crawler and tool adapters.
- Never award points to `NOT_RUN` or `partial` modules. Do not hide coverage limits.
- AI Search Readiness is not AI visibility. Do not add claims about citations, rankings or AI-answer mentions.
- No LLM calls, paid APIs, telemetry, mandatory accounts or external services.
- Do not weaken SSRF protection, URL validation or request limits. `--allow-private` is only for local tests and fixtures.
- HTML reports use embedded CSS only, no JavaScript, and escape all dynamic content.
- Never commit secrets, personal paths, customer data, private site exports or commercial assets.
- Do not commit, push, publish a repository, create a release or publish a case study without explicit maintainer approval.
- Keep Python code lint-clean (`ruff check src tests`) and add tests for every behavior change.
- Write code, docs and reports in English. Report results as `PASS`, `FAIL` or `NOT_RUN`; never claim unverified results.

## Verification

```bash
ruff check src tests
pytest
node --check node/render.mjs && node --check node/axe.mjs && node --check node/lighthouse.mjs
python -m build
openwebquality --version
```
