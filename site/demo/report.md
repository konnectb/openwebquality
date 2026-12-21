# OpenWebQuality report — example.com

- Target: https://example.com/
- Final URL: https://example.com/
- Generated: 2026-12-21T20:43:49Z
- Tool version: 0.1.0 (schema 1.0)
- Overall score: 75/100 (grade C)
- Coverage: 100% of modules fully completed
- Score based on all 6 completed modules.

> **AI Search Readiness vs AI visibility:** This report measures technical readiness (can AI crawlers access, parse and quote the content?). It does not measure citations, rankings or visibility in AI answers.

## Module overview

| Module | Status | Score | Checks | Summary |
| --- | --- | --- | --- | --- |
| Technical SEO | COMPLETED | 51/100 | 10/10 | Completed (10/10 checks): 1 high, 3 medium, 1 low. |
| AI Search Readiness | COMPLETED | 73/100 | 5/5 | Completed (5/5 checks): 1 high, 1 medium, 1 info. |
| Structured Data | COMPLETED | 91/100 | 4/4 | Completed (4/4 checks): 1 medium. |
| Accessibility | COMPLETED | 73/100 | 7/7 | Completed (7/7 checks): 3 medium. |
| Performance | COMPLETED | 100/100 | 1/1 | Completed (1/1 checks): Lighthouse mobile performance score 100/100, 0 findings. |
| Basic Security | COMPLETED | 70/100 | 9/9 | Completed (9/9 checks): 2 medium, 3 low, 1 info. |

## Findings

### Technical SEO

#### [HIGH] High: Missing H1 heading

- Rule: `seo_h1_missing`
- Affected: 1

A clear H1 gives users and crawlers the main topic of the page.

**How to fix:** Add one visible, descriptive H1 that matches search intent.

- `https://example.com/` — `{}`

#### [MEDIUM] Medium: Missing canonical URL

- Rule: `seo_canonical_missing`
- Affected: 1

A canonical URL tells search engines which URL should be indexed.

**How to fix:** Add <link rel="canonical" href="https://..."> with an absolute URL.

- `https://example.com/` — `{}`

#### [MEDIUM] Medium: Missing meta description

- Rule: `seo_meta_description_missing`
- Affected: 1

A meta description helps search and answer engines summarize the page.

**How to fix:** Add a unique meta description that explains the offer and the audience.

- `https://example.com/` — `{}`

#### [MEDIUM] Medium: robots.txt is missing or unavailable

- Rule: `seo_robots_unavailable`
- Affected: 1

robots.txt communicates crawl rules and sitemap location to crawlers.

**How to fix:** Serve a valid /robots.txt with HTTP 200 and declare your sitemap.

- `https://example.com/robots.txt` — `{"status_code": 404}`

#### [LOW] Low: No XML sitemap found

- Rule: `seo_sitemap_missing`
- Affected: 1

A sitemap helps crawlers discover important pages.

**How to fix:** Generate /sitemap.xml with canonical URLs and list it in robots.txt.

- `https://example.com/sitemap.xml` — `{"status_code": 404}`

### AI Search Readiness

#### [HIGH] High: Main content requires JavaScript

- Rule: `ai_content_requires_javascript`
- Affected: 1

Most AI crawlers do not execute JavaScript. Content that appears only after rendering may be invisible to them.

**How to fix:** Server-render the main copy and key headings in the initial HTML response.

- `https://example.com/` — `{"rendered_final_url": "https://example.com/", "rendered_text_chars": 911, "served_text_chars": 171}`

#### [MEDIUM] Medium: Thin server-rendered text content

- Rule: `ai_thin_content`
- Affected: 1

The served HTML contains very little visible text for crawlers and answer engines to quote.

**How to fix:** Add substantive, well-structured copy with clear headings and direct answers on the page.

- `https://example.com/` — `{"served_text_chars": 171}`

#### [INFO] Info: No llms.txt file found (optional)

- Rule: `ai_llms_txt_missing`
- Affected: 1

llms.txt is an emerging, optional convention for guiding AI systems to key content. It is not required and is not an official ranking factor.

**How to fix:** Optionally publish /llms.txt (Markdown) with concise links to your most useful pages.

- `https://example.com/llms.txt` — `{"soft_404": false, "status_code": 404}`

### Structured Data

#### [MEDIUM] Medium: No JSON-LD structured data

- Rule: `sd_jsonld_missing`
- Affected: 1

Structured data helps search engines and AI systems understand the business, page and offers.

**How to fix:** Add valid JSON-LD for WebSite, Organization and the most specific business type (for example ProfessionalService or LocalBusiness).

- `https://example.com/` — `{}`
- References: https://developers.google.com/search/docs/appearance/structured-data/intro-structured-data

### Accessibility

#### [MEDIUM] Medium: axe-core: Document should have one main landmark

- Rule: `a11y_axe_landmark-one-main`
- Affected: 1

Ensure the document has a main landmark

**How to fix:** Review the affected elements and apply the guidance from the Deque axe rule.

- `https://example.com/` — `{"failure": "Fix all of the following:\n  Document does not have a main landmark", "html": "<html lang=\"en\">", "target": ["html"]}`
- References: https://dequeuniversity.com/rules/axe/4.14/landmark-one-main?application=axeAPI

#### [MEDIUM] Medium: axe-core: Page should contain a level-one heading

- Rule: `a11y_axe_page-has-heading-one`
- Affected: 1

Ensure that the page, or at least one of its frames contains a level-one heading

**How to fix:** Review the affected elements and apply the guidance from the Deque axe rule.

- `https://example.com/` — `{"failure": "Fix all of the following:\n  Page must have a level-one heading", "html": "<html lang=\"en\">", "target": ["html"]}`
- References: https://dequeuniversity.com/rules/axe/4.14/page-has-heading-one?application=axeAPI

#### [MEDIUM] Medium: axe-core: All page content should be contained by landmarks

- Rule: `a11y_axe_region`
- Affected: 7

Ensure all page content is contained by landmarks

**How to fix:** Review the affected elements and apply the guidance from the Deque axe rule.

- `https://example.com/` — `{"failure": "Fix any of the following:\n  Some page content is not contained by landmarks", "html": "<p lang=\"en\">This domain is for use in documentation examples without needing permission. This is not a service; avoid relying on it for testing and monitoring purposes.</p>", "target": ["p[lang=\"en\"]"]}`
- `https://example.com/` — `{"failure": "Fix any of the following:\n  Some page content is not contained by landmarks", "html": "<p lang=\"ar\" dir=\"rtl\">هذا النطاق مُخصص للاستخدام في أمثلة التوثيق دون الحاجة إلى إذن. هذه ليست خدمة، يُرجى تجنب الاعتماد عليها لأغراض الاختبار والمراقبة.</p>", "target": ["p[lang=\"ar\"]"]}`
- `https://example.com/` — `{"failure": "Fix any of the following:\n  Some page content is not contained by landmarks", "html": "<p lang=\"zh\">该域名仅用于文档示例，无需获得许可。这并非一项服务，请勿将其用于测试和监控目的。</p>", "target": ["p[lang=\"zh\"]"]}`
- … and 4 more affected item(s).
- References: https://dequeuniversity.com/rules/axe/4.14/region?application=axeAPI

### Basic Security

#### [MEDIUM] Medium: Missing Content-Security-Policy

- Rule: `sec_csp_missing`
- Affected: 1

CSP reduces the impact of script injection and unwanted third-party resources.

**How to fix:** Define a Content-Security-Policy that allows only the sources you need.

- `https://example.com/` — `{}`

#### [MEDIUM] Medium: Missing HSTS header

- Rule: `sec_hsts_missing`
- Affected: 1

Strict-Transport-Security tells browsers to always use HTTPS for this host.

**How to fix:** Add Strict-Transport-Security with a long max-age once HTTPS is stable on all subdomains.

- `https://example.com/` — `{}`

#### [LOW] Low: No clickjacking protection

- Rule: `sec_frame_protection_missing`
- Affected: 1

The page can be framed by other sites, which enables clickjacking.

**How to fix:** Add CSP frame-ancestors 'none' (preferred) or X-Frame-Options: DENY.

- `https://example.com/` — `{}`

#### [LOW] Low: Missing Referrer-Policy header

- Rule: `sec_referrer_policy_missing`
- Affected: 1

A referrer policy limits how much URL data is sent to other sites.

**How to fix:** Add Referrer-Policy: strict-origin-when-cross-origin or a stricter policy.

- `https://example.com/` — `{}`

#### [LOW] Low: Missing X-Content-Type-Options: nosniff

- Rule: `sec_x_content_type_options_missing`
- Affected: 1

Without nosniff, browsers may guess content types and run files unexpectedly.

**How to fix:** Add the header X-Content-Type-Options: nosniff to all responses.

- `https://example.com/` — `{"value": null}`

#### [INFO] Info: Missing Permissions-Policy header (recommended)

- Rule: `sec_permissions_policy_missing`
- Affected: 1

Permissions-Policy restricts access to browser features such as camera, microphone and geolocation.

**How to fix:** Add a Permissions-Policy that disables features the site does not use.

- `https://example.com/` — `{}`

## Coverage notes

**AI Search Readiness**
- Scope: AI search READINESS only (access, parsing and quotable content). This does not measure citations, rankings or visibility in AI answers.
- Live bot probes retry once after transient 429/502/503/504 responses.

**Structured Data**
- No JSON-LD blocks were found; schema type and field checks had nothing to validate.

**Accessibility**
- axe-core scan covers the main page in a desktop viewport only.

**Performance**
- Lighthouse mobile audit on the main page only; lab data, not real-user field data.
- Single Lighthouse run: lab scores can vary between runs due to network and host load. Use --lighthouse-runs 3 (or 5) for a median, or disable performance and track field data separately.

**Basic Security**
- Scope: basic configuration review of the main page only. This is not a vulnerability scan or penetration test.

## Pages audited

| URL | Status | Content-Type | Bytes | ms | Error |
| --- | --- | --- | --- | --- | --- |
| https://example.com/ | 200 | text/html; charset=utf-8 | 577 | 328 |  |

## Method and limits

- Read-only GET requests; max pages: 1; delay: 0.5s.
- URL and redirect validation with SSRF protection (private/loopback targets blocked).
- Scores include only fully completed modules. Partial and not-run modules are never scored.
- Lighthouse performance uses mobile lab conditions on the main page.
- axe-core accessibility scan runs on the main page in a desktop viewport.
- Generated locally with OpenWebQuality 0.1.0 (MIT License).
