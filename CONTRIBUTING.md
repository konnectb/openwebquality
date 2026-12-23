# Contributing to OpenWebQuality

Thank you for helping improve OpenWebQuality. The project values evidence, small focused changes and honest reporting over feature count.

## Development setup

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
ruff check src tests
```

Optional full-coverage tools:

```bash
npm install
npx playwright install chromium
```

Tests must not require network access or optional Node tools. Use local fixtures under `tests/fixtures/` or the loopback HTTP server in `tests/test_crawler_cli.py`.

## What to contribute

Good first contributions:

- Accessibility rules with clear evidence and local fixtures.
- Structured data types and required-field validation.
- Documentation improvements in English.
- Report presentation improvements without JavaScript or external assets.
- Bug reports with a minimal HTML fixture that reproduces the issue.

Please avoid:

- Rules that call LLMs, paid APIs or external data services.
- Checks that require authentication, form submission or intrusive probing.
- Claims about AI citations, rankings or visibility. This project measures readiness only.
- Rules without evidence, tests or a documented rule ID.
- Fabricated metrics, stars, user counts or case-study results.

## Adding or changing a rule

1. Add the rule to the relevant module in `src/openwebquality/checks/`.
2. Use a stable `rule_id` prefixed by the module (`seo_`, `ai_`, `sd_`, `social_`, `a11y_`, `perf_`, `sec_`).
3. Include verifiable evidence (URL, status, snippet, header, selector or metric).
4. Report `NOT_RUN` with a reason when a check cannot execute. Never award points for checks that did not run.
5. Add tests for pass and fail cases in `tests/test_checks.py`.
6. Update `docs/rules.md` and, when scoring changes, `docs/scoring.md`.
7. Run `ruff check src tests` and `pytest -q`.

## Security

- Never commit secrets, real customer data, private site exports or personal information.
- Respect the SSRF protections and request limits. Do not add options that bypass them by default.
- Report vulnerabilities privately as described in `SECURITY.md`.

## Pull requests

- Keep each pull request focused on one problem.
- Describe what changed, why, and the evidence (tests and, if relevant, fixture output).
- Confirm that `ruff check src tests` and `pytest -q` pass.
- Use clear commit messages (Conventional Commits style is welcome).
- New behavior needs tests; documentation changes should be in English.

## Code of conduct

By participating, you agree to follow `CODE_OF_CONDUCT.md`.
