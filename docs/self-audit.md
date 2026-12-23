# Self-audit: OpenWebQuality on konnectb.com

Konnect uses its own site as the public test lab. The
[Self-audit workflow](../.github/workflows/self-audit.yml) runs every Sunday
(and on manual dispatch) against [konnectb.com](https://konnectb.com/), our own site — including the
[Google visibility page](https://konnectb.com/es/visibilidad-en-google)
that this laboratory work produced.

## Badge

[![Self-audit](https://github.com/konnectb/openwebquality/actions/workflows/self-audit.yml/badge.svg)](https://github.com/konnectb/openwebquality/actions/workflows/self-audit.yml)

Add the line above to the README once the workflow is merged to `main`
(badges only resolve for workflows on the default branch).

## Legal / permitted crawling safeguards

- Owner-authorized target only (our own site); read-only audit.
- `robots.txt` is respected — the workflow never passes the
  `--owner-authorized` robots bypass.
- Identifiable default user-agent (`OpenWebQuality/<version>`), 1 second
  delay between requests, maximum 5 same-origin pages, 10 link checks.
- Facebook/Instagram profiles are owner-declared for shape and consistency
  validation only; profiles are never fetched or scraped.
- No login, CAPTCHA, paywall, or block circumvention; no personal data
  collection.
- The score measures readiness, never rankings, AI citations, followers,
  or sales.

## Report

Each run publishes the score in the job summary and uploads the full
HTML/JSON/Markdown/SARIF report as the `self-audit-konnectb` artifact
(retained 90 days).
