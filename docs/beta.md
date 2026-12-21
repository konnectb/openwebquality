# OpenWebQuality beta program

OpenWebQuality `0.1.0` is an early public beta. The beta program is simple: test the tool on a site you own or are authorized to audit, then share honest feedback in public GitHub issues.

There is no signup form, no email list and no paid tier. Participation happens through GitHub issues and pull requests.

## Who it is for

- Developers and site owners who want reproducible quality checks.
- SEO and AI-search consultants who need evidence-based audits for client work.
- Agencies evaluating a lightweight, local-first alternative to dashboard-only tools.

## How to join

1. Install OpenWebQuality with one of the methods in the [README](../README.md#quick-start):
   - **Release wheel:** fast static checks, no clone needed.
   - **From source:** full coverage with optional Playwright, axe-core and Lighthouse.
2. Run an audit on a site you own or are authorized to test:

   ```bash
   openwebquality audit https://your-site.example --max-pages 1 --delay 0.5 --output reports
   ```

3. Open the report files in `reports/`. Review the score, coverage, findings, evidence and proposed fixes. Check whether coverage and limits are clear.
4. Send feedback with the [beta feedback form](https://github.com/konnectb/openwebquality/issues/new?template=beta_feedback.yml):

   - What worked well.
   - What failed, looked wrong or was confusing.
   - Any false positive or false negative findings, with the rule ID if possible.
   - What is missing for your workflow.
   - Whether coverage and limits felt honest.

5. Report reproducible bugs with the [bug report form](https://github.com/konnectb/openwebquality/issues/new?template=bug_report.yml). Include the exact command, version and the smallest reproduction you can share.
6. Report security vulnerabilities privately as described in [SECURITY.md](../SECURITY.md). Do not open a public issue for a vulnerability.

## What to test

- Static audit from the release wheel without Node.js. Do partial and not-run modules appear clearly and stay excluded from the score?
- Full-coverage audit from source with `--max-pages`, `--delay`, `--lighthouse-runs 3` and `--format html,json,md,sarif`.
- Baseline comparison with `--compare baseline.json` and the regression gate `--fail-on`.
- GitHub Action usage from `konnectb/openwebquality@v0.1.0`.
- False positives and false negatives in Technical SEO, AI Search Readiness, Structured Data, Accessibility, Performance or Basic Security.
- Documentation clarity for installation, flags, scoring, coverage and known limits.
- Windows, macOS and Linux installation behavior.

## Privacy and safety rules

- Beta feedback is public on GitHub unless a maintainer explicitly arranges another channel.
- Never include secrets, API keys, cookies, private customer data, internal URLs or personal file paths.
- Do not paste full reports from sites you do not own or lack permission to discuss. Share the minimum evidence needed.
- Do not mention third-party sites you are not authorized to test.
- Only audit sites you own or are authorized to test. OpenWebQuality sends read-only GET requests and does not perform vulnerability scanning.

## What to expect

- This is a best-effort community beta. There is no SLA, support contract or guaranteed response time.
- Feedback shapes `0.1.x` releases. There is no committed roadmap date for any specific feature.
- We may ask follow-up questions in the issue thread.
- Accepted contributions are credited in release notes or the pull request unless you prefer otherwise.

## Current known limits

- Performance uses a single Lighthouse mobile run on the main page by default; use `--lighthouse-runs 3` for median lab values. Lab data still varies.
- axe-core runs on the main page in a desktop viewport only.
- Basic Security is a configuration review, not a vulnerability scan or penetration test.
- Full coverage (Playwright render, axe-core, Lighthouse) requires a source checkout with Node.js 20+ and optional Node dependencies installed. The published wheel runs static checks only.
- AI Search Readiness measures readiness (access, parsing, quotable content), not citations, rankings or visibility in AI answers.
- PyPI and npm packages are not published; use the GitHub release wheel or source install.

Thanks for helping make OpenWebQuality more useful and more honest.
