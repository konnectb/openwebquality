# Rule catalog

Rules are deterministic and use stable IDs for baseline comparison. `info` findings are recommendations and never reduce a score.

## Technical SEO (`technical_seo`)

| Rule ID | Severity | What it checks |
| --- | --- | --- |
| `seo_page_fetch_error` | critical | A page could not be fetched |
| `seo_http_server_error` | critical | Page returns HTTP 5xx |
| `seo_http_client_error` | high | Page returns HTTP 4xx |
| `seo_title_missing` | high | Missing or empty `<title>` |
| `seo_title_too_long` | low | Title longer than 65 characters |
| `seo_meta_description_missing` | medium | Missing meta description |
| `seo_meta_description_too_long` | low | Meta description longer than 165 characters |
| `seo_h1_missing` | high | No H1 heading |
| `seo_multiple_h1` | medium | More than one H1 heading |
| `seo_canonical_missing` | medium | No canonical link |
| `seo_canonical_multiple` | medium | More than one canonical link |
| `seo_canonical_not_absolute` | medium | Canonical is relative |
| `seo_canonical_cross_origin` | medium | Canonical points to another origin |
| `seo_hreflang_duplicate` | low | Duplicate hreflang code |
| `seo_hreflang_relative` | medium | Hreflang URL is not absolute |
| `seo_hreflang_invalid_code` | low | Unrecognized hreflang code |
| `seo_hreflang_no_self` | low | Hreflang set does not reference the current page |
| `seo_hreflang_no_x_default` | low | Hreflang set has no `x-default` |
| `seo_noindex` | high | Meta robots or X-Robots-Tag contains `noindex` |
| `seo_robots_unavailable` | medium / low | robots.txt returns 404/410 (medium) or another non-200 status (low) |
| `seo_sitemap_broken` | medium | Sitemap declared in robots.txt is unreachable |
| `seo_sitemap_missing` | low | No sitemap at `/sitemap.xml` and none declared |
| `seo_broken_internal_links` | high | Same-origin internal links return 4xx/5xx or fail (bounded by `--check-links`) |

## AI Search Readiness (`ai_readiness`)

Scope: technical readiness only. Does not measure citations, rankings or visibility in AI answers.

| Rule ID | Severity | What it checks |
| --- | --- | --- |
| `ai_bot_blocked_by_robots` | high | robots.txt disallows an AI bot on the main page path (GPTBot, OAI-SearchBot, ChatGPT-User, ClaudeBot, PerplexityBot) |
| `ai_bot_access_failed` | high / medium | Live probe with a bot user agent returned an error. HTTP 429 is medium (rate limiting or bot protection, possibly transient); other 4xx/5xx are high |
| `ai_llms_txt_missing` | info | `/llms.txt` returned 404/410 (optional, emerging convention; soft-404 HTML is treated as missing) |
| `ai_llms_txt_unavailable` | info | `/llms.txt` returned another error status |
| `ai_content_requires_javascript` | high | Served HTML has little visible text while the rendered page has substantial text |
| `ai_thin_content` | medium | Served HTML main page has fewer than 300 visible text characters |
| `ai_weak_heading_structure` | low | Substantial text but no H2/H3 headings |

## Structured Data (`structured_data`)

| Rule ID | Severity | What it checks |
| --- | --- | --- |
| `sd_jsonld_missing` | medium | No `application/ld+json` blocks on a page |
| `sd_jsonld_invalid` | high | JSON-LD block cannot be parsed |
| `sd_recommended_types_missing` | low | JSON-LD exists but has neither `WebSite` nor `Organization` |
| `sd_business_type_missing` | info | JSON-LD exists but no specific business/service type |
| `sd_required_fields_missing` | medium | Missing required fields: WebSite/Organization `name`, `url`; LocalBusiness `name`, `address`; specific `*Service` `name` |
| `sd_url_mismatch` | low | Entity `url` points to another origin |

## Social / Meta (`social_meta`)

How the page renders when shared on Facebook, Instagram, WhatsApp and X/Twitter.
The main page `og:image` is fetched once by the crawler (bounded, SSRF-validated)
for reachability and byte weight; all other rules are pure over served HTML.
`fb:app_id` and `twitter:site` are recommendations (`info`) and never reduce a score.
Entity identity triangulates three legitimate sources — owner-declared profiles
(`--profiles owq.toml` or `--profile platform=url`), visible profile links and
schema `sameAs` — for Facebook, Instagram, TikTok, YouTube, WhatsApp, Google
Maps, LinkedIn and X. Profiles are never fetched or scraped; only URL shape
and cross-source consistency are checked.

| Rule ID | Severity | What it checks |
| --- | --- | --- |
| `social_og_missing` | medium | Missing any of `og:title`, `og:description`, `og:type`, `og:url`, `og:image` |
| `social_og_url_invalid` | low | `og:url` is relative or points to another origin |
| `social_og_locale_invalid` | low | `og:locale` missing, not in `language_TERRITORY` form (for example `en_US`), or its language disagrees with `<html lang>` |
| `social_og_locale_alternate_missing` | low | Hreflang declares several languages but `og:locale:alternate` does not cover the other languages |
| `social_og_image_dimensions` | low | `og:image:width`/`height` missing or declared below 600x315 (1200x630 recommended) |
| `social_og_image_unreachable` | medium | Main page `og:image` probe returned an error status, a fetch error, or a non-image content type |
| `social_og_image_heavy` | low | Main page `og:image` weighs more than 500,000 bytes |
| `social_twitter_card_missing` | low | `twitter:card` missing/invalid, or card title/description/image missing from both Twitter and Open Graph tags |
| `social_twitter_site_missing` | info | `twitter:site` missing or not a valid `@handle` |
| `social_fb_app_id_missing` | info | No `fb:app_id` declared (optional; never invent one) |
| `social_fb_app_id_invalid` | low | `fb:app_id` is not numeric |
| `social_sameas_invalid` | low | Schema `sameAs` contains non-HTTPS profile URLs |
| `social_profiles_missing` | low | No social profiles in schema `sameAs` and no visible social profile links |
| `social_sameas_incomplete` | info | Visible social links exist but are not declared in schema `sameAs` |
| `social_profile_url_invalid` | low | Declared, visible or `sameAs` URL is not a canonical business profile (share/video/post/group/malformed; Facebook `profile.php?id=`, Instagram `/p/`, TikTok short link, YouTube video link, invalid WhatsApp number, declared platform mismatch) |
| `social_profile_url_noncanonical` | info | Profile URL resolves but is not canonical (http, mobile host, tracking parameters, legacy/short link, deep profile path) |
| `social_profile_mismatch` | medium | Declared profiles, visible links and `sameAs` point to different accounts on the same platform |
| `social_profile_not_connected` | low / info | Owner-declared profile missing as visible link and/or in `sameAs` (low); without declared profiles, visible profile missing from `sameAs` (info). WhatsApp needs the visible link only |
| `social_profile_undeclared` | info | Site links a platform absent from the owner-declared profile list |
| `social_handle_inconsistent` | info | Handles differ across Facebook/Instagram/TikTok/YouTube/X |
| `social_entity_name_mismatch` | low | `og:site_name` differs from business schema name (legal suffixes ignored) |
| `social_entity_logo_missing` | info | Business JSON-LD has no `logo` |
| `social_favicon_missing` | info | No favicon link declared |

## Accessibility (`accessibility`)

Static rules run on all crawled HTML pages. The axe-core rule set runs on the main page in a desktop viewport.

| Rule ID | Severity | What it checks |
| --- | --- | --- |
| `a11y_html_lang_missing` | medium | `<html>` has no `lang` |
| `a11y_image_alt_missing` | medium | `<img>` without an `alt` attribute |
| `a11y_form_control_unlabeled` | high | Form control without label, aria-label, aria-labelledby or title |
| `a11y_heading_order` | low | Heading levels skip a level |
| `a11y_link_name_missing` | medium | Link or button without an accessible name |
| `a11y_iframe_title_missing` | low | Iframe without `title` |
| `a11y_axe_<rule>` | mapped | axe-core violation. Impact maps to severity: critical→critical, serious→high, moderate→medium, minor→low. Static equivalents (`html-has-lang`, `image-alt`, `label`, `link-name`, `button-name`, `frame-title`) are skipped to avoid duplicates |

## Performance (`performance`)

Lighthouse mobile audit on the main page (single run, lab data). The module score equals the Lighthouse performance score.

| Rule ID | Severity | Threshold |
| --- | --- | --- |
| `perf_score_low` | high (<50) / medium (<90) | Lighthouse performance score |
| `perf_lcp_slow` | high (>4000 ms) / medium (>2500 ms) | Largest Contentful Paint |
| `perf_cls_high` | high (>0.25) / medium (>0.10) | Cumulative Layout Shift |
| `perf_tbt_high` | medium (>600 ms) / low (>200 ms) | Total Blocking Time |
| `perf_page_weight_high` | low (>2,000,000 bytes) | Total byte weight |

## Basic Security (`security`)

Configuration review of the main page response. Not a penetration test.

| Rule ID | Severity | What it checks |
| --- | --- | --- |
| `sec_https_missing` | high | Final URL is not HTTPS |
| `sec_hsts_missing` | medium | HTTPS page without `Strict-Transport-Security` |
| `sec_csp_missing` | medium | Missing `Content-Security-Policy` |
| `sec_csp_weak` | low / info | Directive-aware CSP parsing (with `default-src` fallback): `unsafe-inline`/`unsafe-eval` effective for scripts (`script-src`/`default-src`) is `low`; `unsafe-inline` effective only for styles (`style-src`) is `info` and never reduces the score; unsafe tokens in unrelated directives are ignored |
| `sec_x_content_type_options_missing` | low | Missing `X-Content-Type-Options: nosniff` |
| `sec_referrer_policy_missing` | low | Missing `Referrer-Policy` |
| `sec_permissions_policy_missing` | info | Missing `Permissions-Policy` |
| `sec_frame_protection_missing` | low | No `X-Frame-Options` and no CSP `frame-ancestors` |
| `sec_mixed_active_content` | high | HTTP script, stylesheet or iframe on an HTTPS page |
| `sec_mixed_passive_content` | low | HTTP image or media on an HTTPS page |
| `sec_cookie_missing_secure` | medium | Cookie without `Secure` |
| `sec_cookie_samesite_missing` | low | Cookie without `SameSite` |
| `sec_cookie_missing_httponly` | low | Cookie with a session-like name (`sess`, `token`, `auth`, `jwt`, `sid`) without `HttpOnly` |
