# Free vs. premium roadmap

OpenWebQuality stays useful as a free, open-source (MIT) diagnostic tool.
Commercial, personalized services built on top of it remain separate and are
not part of this repository.

## Free in this repository (generic, MIT)

1. **OWQ-02 multi-page analysis** — sitemap coverage, orphan pages,
   duplicates, and internal-link structure.
2. **Structured data and entity checks** — schema depth and `sameAs`
   consistency.
3. **Local readiness** — NAP/schema/Google Business Profile link checks,
   without scraping.
4. **AI-search readiness** — `llms.txt`, AI crawler robots rules, and
   readiness vs. visibility guidance.
5. **Performance guidance** — Lighthouse lab/field medians and practical
   TBT/image recommendations.
6. **Passive security checks** — CSP directives, headers, cookies, and
   SPF/DKIM/DMARC presence.
7. **Conversion readiness** — CTA, form, trust, and mobile checks, without
   invented conversion rates.
8. **Actionable reports** — English/Spanish output, before/after compare,
   and JSON/SARIF exports.
9. **Accessibility** — axe-based and static checks.
10. **Anonymized examples** — fixtures, documentation, and tests.

## Premium / personalized (not in this repository)

- Virtual-assistant knowledge bases, widgets, and messaging handoffs.
- Diagnostic interpretation, 30/60/90-day plans, and implementation.
- Per-client SEO, content, social, branding, and profile work.
- Hosted monitoring, alerts, dashboards, and authorized third-party APIs
  (for example Search Console, GA4, or Meta).
- CRM, payment, and messaging-platform integrations and automations.
- Consented private data, private benchmarks, and any future ML/DL work.
- Support, training, and SLAs.

## Never committed here

Secrets or tokens, private commercial website code, internal pricing or
strategy, client/prospect data, chats, private addresses, proprietary
assistant code, or internal prompts.

## Suggested order

Beta with 5-10 real businesses -> OWQ-02 -> release -> PyPI/Marketplace ->
hosted premium services once there are paying clients.
