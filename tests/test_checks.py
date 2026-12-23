"""Module check tests using local HTML fixtures (no network)."""

from __future__ import annotations

from conftest import GOOD_HEADERS, default_bot_probes, make_crawl, make_page

from openwebquality.checks import (
    accessibility,
    ai_readiness,
    performance,
    security,
    social_meta,
    structured_data,
    technical_seo,
)
from openwebquality.scoring import compute_overall


def rule_ids(module_result):
    return {finding.rule_id for finding in module_result.findings}


# ---------------------------------------------------------------------------
# Technical SEO
# ---------------------------------------------------------------------------

def test_technical_seo_good_page_is_clean(good_html, default_options):
    result = technical_seo.run(make_crawl(good_html), default_options)
    assert result.status == "completed"
    assert result.checks_run == result.checks_total == 10
    assert result.score == 100
    assert result.findings == []


def test_technical_seo_flags_issues(issues_html, default_options):
    crawl = make_crawl(
        issues_html,
        internal_links={"total": 2, "checked": 2, "broken": [{"url": "https://example.com/x", "status": 404, "error": None}],
                        "broken_count": 1, "truncated": False, "skipped_by_robots": 0, "available": True},
    )
    result = technical_seo.run(crawl, default_options)
    ids = rule_ids(result)
    assert {
        "seo_title_missing",
        "seo_meta_description_missing",
        "seo_multiple_h1",
        "seo_canonical_missing",
        "seo_noindex",
        "seo_broken_internal_links",
    } <= ids
    assert result.status == "completed"
    assert 0 <= result.score < 100
    assert result.score == max(0, 100 - (18 + 9 + 9 + 9 + 18 + 18))


def test_technical_seo_flags_broken_robots_and_sitemap(good_html, default_options):
    crawl = make_crawl(
        good_html,
        robots_status=404,
        robots_text=None,
        sitemap={"url": "https://example.com/sitemap.xml", "source": "default", "status": 404,
                 "in_robots": False, "error": None},
    )
    result = technical_seo.run(crawl, default_options)
    assert "seo_robots_unavailable" in rule_ids(result)
    assert "seo_sitemap_missing" in rule_ids(result)


def test_technical_seo_not_run_when_html_unavailable(default_options):
    crawl = make_crawl("", pages=[] if False else [make_page("", status_code=200, content_type="text/html")])
    # Empty body is not parseable HTML; modules must report NOT_RUN instead of awarding points.
    result = technical_seo.run(crawl, default_options)
    assert result.status == "partial"
    assert result.checks_run < result.checks_total


# ---------------------------------------------------------------------------
# AI Search Readiness
# ---------------------------------------------------------------------------

def test_ai_readiness_states_scope_and_completes_with_tools(good_html, default_options):
    crawl = make_crawl(
        good_html,
        llms={"url": "https://example.com/llms.txt", "status": 200, "soft_404": False, "error": None},
        rendered={"status": "ok", "final_url": "https://example.com/", "text": "Rendered body content " * 40},
    )
    result = ai_readiness.run(crawl, default_options)
    assert result.status == "completed"
    assert result.checks_run == result.checks_total == 5
    assert result.score == 100
    assert any("does not measure" in note.lower() for note in result.notes)
    assert any("READINESS" in note for note in result.notes)


def test_ai_readiness_partial_when_renderer_not_run(good_html, default_options):
    crawl = make_crawl(good_html)
    result = ai_readiness.run(crawl, default_options)
    assert result.status == "partial"
    assert result.checks_run == 4
    assert result.checks_total == 5
    assert any("NOT_RUN" in note for note in result.notes)
    # Info-level llms finding does not reduce the partial score.
    assert "ai_llms_txt_missing" in rule_ids(result)
    assert result.score == 100


def test_ai_readiness_detects_robots_block_and_live_failure(good_html, default_options):
    robots = "User-agent: *\nAllow: /\n\nUser-agent: GPTBot\nDisallow: /\n"
    probes = default_bot_probes()
    probes["OAI-SearchBot"]["status"] = 403
    crawl = make_crawl(
        good_html,
        robots_text=robots,
        bot_probes=probes,
        llms={"url": "https://example.com/llms.txt", "status": 200, "soft_404": False, "error": None},
        rendered={"status": "ok", "final_url": "https://example.com/", "text": "Rendered body content " * 40},
    )
    result = ai_readiness.run(crawl, default_options)
    blocked = [f for f in result.findings if f.rule_id == "ai_bot_blocked_by_robots"]
    failed = [f for f in result.findings if f.rule_id == "ai_bot_access_failed"]
    assert blocked and blocked[0].severity == "high"
    assert any(item.evidence.get("bot") == "GPTBot" for item in blocked[0].instances)
    assert failed and any(item.evidence.get("bot") == "OAI-SearchBot" for item in failed[0].instances)
    assert result.status == "completed"


def test_ai_rate_limited_probe_is_medium_and_not_definitive(good_html, default_options):
    probes = default_bot_probes()
    probes["OAI-SearchBot"]["status"] = 429
    crawl = make_crawl(
        good_html,
        bot_probes=probes,
        llms={"url": "https://example.com/llms.txt", "status": 200, "soft_404": False, "error": None},
        rendered={"status": "ok", "final_url": "https://example.com/", "text": "Rendered body content " * 40},
    )
    result = ai_readiness.run(crawl, default_options)
    finding = next(f for f in result.findings if f.rule_id == "ai_bot_access_failed")
    assert finding.severity == "medium"
    assert "not proof" in finding.message.lower()
    assert any(inst.evidence.get("status_code") == 429 for inst in finding.instances)


def test_ai_readiness_detects_javascript_dependency_and_thin_content(default_options):
    html = "<!doctype html><html lang='en'><head><title>App</title></head><body><div id='root'>Loading</div></body></html>"
    crawl = make_crawl(
        html,
        llms={"url": "https://example.com/llms.txt", "status": 200, "soft_404": False, "error": None},
        rendered={"status": "ok", "final_url": "https://example.com/", "text": "Substantive rendered content. " * 80},
    )
    result = ai_readiness.run(crawl, default_options)
    ids = rule_ids(result)
    assert "ai_content_requires_javascript" in ids
    assert "ai_thin_content" in ids
    js_finding = next(f for f in result.findings if f.rule_id == "ai_content_requires_javascript")
    assert js_finding.severity == "high"


# ---------------------------------------------------------------------------
# Structured Data
# ---------------------------------------------------------------------------

def test_structured_data_good_fixture(good_html, default_options):
    result = structured_data.run(make_crawl(good_html), default_options)
    assert result.status == "completed"
    assert result.checks_run == result.checks_total == 4
    assert result.score == 100


def test_structured_data_invalid_json(issues_html, default_options):
    result = structured_data.run(make_crawl(issues_html), default_options)
    assert "sd_jsonld_invalid" in rule_ids(result)
    assert next(f for f in result.findings if f.rule_id == "sd_jsonld_invalid").severity == "high"
    assert result.status == "completed"


def test_structured_data_missing_jsonld(default_options):
    html = "<!doctype html><html lang='en'><head><title>No schema</title></head><body><h1>Hi</h1></body></html>"
    result = structured_data.run(make_crawl(html), default_options)
    assert "sd_jsonld_missing" in rule_ids(result)
    assert result.status == "completed"
    assert result.score == 91


def test_structured_data_missing_required_fields(default_options):
    html = (
        "<!doctype html><html lang='en'><head><title>Schema</title>"
        "<script type='application/ld+json'>{\"@type\": \"Organization\"}</script>"
        "</head><body><h1>Hi</h1></body></html>"
    )
    result = structured_data.run(make_crawl(html), default_options)
    ids = rule_ids(result)
    assert "sd_required_fields_missing" in ids
    assert "sd_recommended_types_missing" not in ids  # no valid schema at all -> field finding only? (Organization is valid)
    finding = next(f for f in result.findings if f.rule_id == "sd_required_fields_missing")
    assert set(finding.instances[0].evidence["missing_fields"]) == {"name", "url"}


# ---------------------------------------------------------------------------
# Accessibility
# ---------------------------------------------------------------------------

def test_accessibility_good_fixture_with_axe(good_html, default_options):
    crawl = make_crawl(good_html, axe={"status": "ok", "final_url": "https://example.com/", "violations": []})
    result = accessibility.run(crawl, default_options)
    assert result.status == "completed"
    assert result.checks_run == result.checks_total == 7
    assert result.score == 100


def test_accessibility_static_issues_and_partial_without_axe(issues_html, default_options):
    result = accessibility.run(make_crawl(issues_html), default_options)
    ids = rule_ids(result)
    assert {
        "a11y_html_lang_missing",
        "a11y_image_alt_missing",
        "a11y_form_control_unlabeled",
        "a11y_heading_order",
        "a11y_link_name_missing",
        "a11y_iframe_title_missing",
    } <= ids
    assert result.status == "partial"
    assert result.checks_run == 6
    assert result.checks_total == 7
    assert any("NOT_RUN" in note for note in result.notes)


def test_accessibility_axe_violations_are_mapped(issues_html, default_options):
    violations = [
        {"id": "color-contrast", "impact": "serious", "help": "Elements must meet minimum color contrast",
         "description": "Contrast issue", "helpUrl": "https://dequeuniversity.com/rules/axe/4.10/color-contrast",
         "nodeCount": 2, "nodes": [{"target": ["p"], "html": "<p>Short</p>", "failureSummary": "Fix contrast"}]},
        {"id": "image-alt", "impact": "critical", "help": "Images must have alternate text",
         "description": "Duplicate of static rule", "helpUrl": None, "nodeCount": 1, "nodes": []},
    ]
    crawl = make_crawl(issues_html, axe={"status": "ok", "final_url": "https://example.com/", "violations": violations})
    result = accessibility.run(crawl, default_options)
    ids = rule_ids(result)
    assert "a11y_axe_color-contrast" in ids
    assert "image-alt" not in ids
    assert "a11y_axe_image-alt" not in ids
    finding = next(f for f in result.findings if f.rule_id == "a11y_axe_color-contrast")
    assert finding.severity == "high"
    assert finding.affected_count == 2
    assert result.status == "completed"


# ---------------------------------------------------------------------------
# Security
# ---------------------------------------------------------------------------

def test_security_good_headers_have_no_findings(good_html, default_options):
    result = security.run(make_crawl(good_html, headers=GOOD_HEADERS), default_options)
    assert result.status == "completed"
    assert result.checks_run == result.checks_total == 9
    assert result.findings == []
    assert result.score == 100


def _security_with_csp(good_html, default_options, csp):
    headers = {**GOOD_HEADERS, "content-security-policy": csp}
    return security.run(make_crawl(good_html, headers=headers), default_options)


def test_security_csp_style_only_unsafe_inline_is_info_without_penalty(good_html, default_options):
    # Nonce + strict-dynamic scripts; only styles allow inline (e.g. Motion).
    result = _security_with_csp(
        good_html,
        default_options,
        "default-src 'self'; script-src 'self' 'nonce-abc123' 'strict-dynamic'; "
        "style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'self'",
    )
    assert rule_ids(result) == {"sec_csp_weak"}
    finding = result.findings[0]
    assert finding.severity == "info"
    assert finding.instances[0].evidence["style_unsafe_inline_directives"] == ["style-src"]
    assert finding.instances[0].evidence["script_unsafe_inline_directives"] == []
    assert finding.instances[0].evidence["contains_unsafe_eval"] is False
    assert result.score == 100  # info findings never reduce the score


def test_security_csp_script_unsafe_inline_or_eval_is_low(good_html, default_options):
    for csp in (
        "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self'",
        "default-src 'self'; script-src 'self' 'unsafe-eval'; style-src 'self'",
        "default-src 'unsafe-inline'",  # inherited by scripts and styles
        "default-src 'unsafe-eval'",  # inherited by scripts
    ):
        result = _security_with_csp(good_html, default_options, csp)
        finding = next(f for f in result.findings if f.rule_id == "sec_csp_weak")
        assert finding.severity == "low", csp
        assert result.score == 96, csp


def test_security_csp_default_unsafe_overridden_for_scripts(good_html, default_options):
    # script-src overrides default-src, but styles still inherit it: info only.
    result = _security_with_csp(
        good_html,
        default_options,
        "default-src 'unsafe-inline' 'unsafe-eval'; "
        "script-src 'self' 'nonce-abc123' 'strict-dynamic'; frame-ancestors 'none'",
    )
    finding = next(f for f in result.findings if f.rule_id == "sec_csp_weak")
    assert finding.severity == "info"
    assert finding.instances[0].evidence["style_unsafe_inline_directives"] == ["default-src"]
    assert result.score == 100

    # Both script and style override default-src: no effective unsafe allowance.
    result = _security_with_csp(
        good_html,
        default_options,
        "default-src 'unsafe-inline' 'unsafe-eval'; script-src 'self'; style-src 'self'; "
        "frame-ancestors 'none'",
    )
    assert result.findings == []
    assert result.score == 100


def test_security_csp_unsafe_tokens_in_unrelated_directives_are_ignored(
    good_html, default_options
):
    result = _security_with_csp(
        good_html,
        default_options,
        "default-src 'self'; script-src 'self' https://unsafe-inline.example.com; "
        "style-src 'self' 'unsafe-eval'; img-src 'self' 'unsafe-inline'; "
        "frame-ancestors 'none'",
    )
    assert result.findings == []
    assert result.score == 100


def test_security_flags_missing_headers_and_mixed_content(issues_html, default_options):
    crawl = make_crawl(issues_html, headers={"content-type": "text/html; charset=utf-8"})
    result = security.run(crawl, default_options)
    ids = rule_ids(result)
    assert {
        "sec_hsts_missing",
        "sec_csp_missing",
        "sec_x_content_type_options_missing",
        "sec_referrer_policy_missing",
        "sec_permissions_policy_missing",
        "sec_frame_protection_missing",
        "sec_mixed_active_content",
    } <= ids
    assert result.status == "completed"
    assert result.score == max(0, 100 - (9 + 9 + 4 + 4 + 0 + 4 + 18))


def test_security_flags_http_target_and_insecure_cookie(good_html, default_options):
    headers = {
        "content-type": "text/html; charset=utf-8",
        "set-cookie": ["locale=en; Path=/; SameSite=Lax", "auth=abc; Path=/; SameSite=Lax"],
    }
    crawl = make_crawl(good_html, url="http://example.com/", headers=headers)
    result = security.run(crawl, default_options)
    ids = rule_ids(result)
    assert "sec_https_missing" in ids
    assert next(f for f in result.findings if f.rule_id == "sec_https_missing").severity == "high"
    assert "sec_cookie_missing_secure" in ids
    assert "sec_cookie_missing_httponly" in ids


# ---------------------------------------------------------------------------
# Performance
# ---------------------------------------------------------------------------

def test_performance_not_run_has_no_score(good_html, default_options):
    result = performance.run(make_crawl(good_html), default_options)
    assert result.status == "not_run"
    assert result.score is None
    assert result.checks_run == 0
    assert any("NOT_RUN" in note for note in result.notes)
    overall = compute_overall([result])
    assert overall.score is None
    assert overall.grade == "NOT RATED"


def test_performance_uses_lighthouse_score_and_metrics(good_html, default_options):
    lighthouse = {
        "status": "ok",
        "final_url": "https://example.com/",
        "performance_score": 62,
        "audits": {
            "lcp": {"numericValue": 3200, "displayValue": "3.2 s"},
            "cls": {"numericValue": 0.05, "displayValue": "0.05"},
            "tbt": {"numericValue": 250, "displayValue": "250 ms"},
            "weight": {"numericValue": 900_000},
        },
    }
    result = performance.run(make_crawl(good_html, lighthouse=lighthouse), default_options)
    assert result.status == "completed"
    assert result.score == 62
    assert result.checks_run == result.checks_total == 1
    ids = rule_ids(result)
    assert ids == {"perf_score_low", "perf_lcp_slow", "perf_tbt_high"}
    assert "62/100" in result.summary


def test_performance_very_slow_page_is_high_severity(good_html, default_options):
    lighthouse = {
        "status": "ok",
        "final_url": "https://example.com/",
        "performance_score": 35,
        "audits": {
            "lcp": {"numericValue": 5000},
            "cls": {"numericValue": 0.3},
            "tbt": {"numericValue": 900},
            "weight": {"numericValue": 3_000_000},
        },
    }
    result = performance.run(make_crawl(good_html, lighthouse=lighthouse), default_options)
    severities = {finding.rule_id: finding.severity for finding in result.findings}
    assert severities["perf_score_low"] == "high"
    assert severities["perf_lcp_slow"] == "high"
    assert severities["perf_cls_high"] == "high"
    assert severities["perf_tbt_high"] == "medium"
    assert severities["perf_page_weight_high"] == "low"
    assert result.score == 35


def test_performance_uses_median_of_multiple_lighthouse_runs(good_html, default_options):
    runs = [
        {"final_url": "https://example.com/", "performance_score": 80,
         "audits": {"lcp": {"numericValue": 2000}, "cls": {"numericValue": 0.04},
                    "tbt": {"numericValue": 100}, "weight": {"numericValue": 900_000}}},
        {"final_url": "https://example.com/", "performance_score": 100,
         "audits": {"lcp": {"numericValue": 4000}, "cls": {"numericValue": 0.06},
                    "tbt": {"numericValue": 300}, "weight": {"numericValue": 1_100_000}}},
        {"final_url": "https://example.com/", "performance_score": 90,
         "audits": {"lcp": {"numericValue": 3000}, "cls": {"numericValue": 0.05},
                    "tbt": {"numericValue": 200}, "weight": {"numericValue": 1_000_000}}},
    ]
    lighthouse = {"status": "ok", "requested_runs": 3, "successful_runs": 3,
                  "scores": [80, 100, 90], "runs": runs, "errors": []}
    result = performance.run(make_crawl(good_html, lighthouse=lighthouse), default_options)
    assert result.status == "completed"
    assert result.checks_total == 3
    assert result.checks_run == 3
    assert result.score == 90
    assert "median" in result.summary
    assert "90/100" in result.summary
    ids = rule_ids(result)
    assert "perf_score_low" not in ids
    assert "perf_tbt_high" not in ids  # median TBT is exactly 200 ms, not above the threshold
    lcp_finding = next(f for f in result.findings if f.rule_id == "perf_lcp_slow")
    assert lcp_finding.severity == "medium"
    assert lcp_finding.instances[0].evidence["lcp_ms"] == 3000
    assert lcp_finding.instances[0].evidence["lighthouse_scores"] == [80, 100, 90]
    assert any("Median of 3" in note for note in result.notes)


def test_performance_is_partial_when_some_lighthouse_runs_fail(good_html, default_options):
    runs = [
        {"final_url": "https://example.com/", "performance_score": 80, "audits": {}},
        {"final_url": "https://example.com/", "performance_score": 86, "audits": {}},
    ]
    lighthouse = {"status": "ok", "requested_runs": 3, "successful_runs": 2, "scores": [80, 86],
                  "runs": runs, "errors": ["Run 2: Tool timed out after 150 seconds."]}
    result = performance.run(make_crawl(good_html, lighthouse=lighthouse), default_options)
    assert result.status == "partial"
    assert result.checks_total == 3
    assert result.checks_run == 2
    assert result.score == 83
    assert "Partial coverage" in result.summary
    assert any("NOT_RUN" in note for note in result.notes)
    overall = compute_overall([result])
    assert overall.score is None
    assert overall.grade == "NOT RATED"
    assert overall.partial_modules == ["performance"]


# ---------------------------------------------------------------------------
# Hreflang attribute-name casing (Next.js hrefLang regression)
# ---------------------------------------------------------------------------

def test_hreflang_nextjs_camelcase_attributes_are_recognized(default_options):
    # Next.js-style served markup: camelCase hrefLang, en/es/x-default cluster
    # that references the current page. No hreflang finding may be raised.
    html = (
        "<!doctype html><html lang='en'><head><title>Konnect-style fixture</title>"
        "<meta name='description' content='Bilingual fixture page for hreflang casing.'>"
        "<link rel='canonical' href='https://example.com/'>"
        "<link rel='alternate' hrefLang='en' href='https://example.com/'>"
        "<link rel='alternate' hrefLang='es' href='https://example.com/es'>"
        "<link rel='alternate' hrefLang='x-default' href='https://example.com/'>"
        "</head><body><h1>Fixture</h1></body></html>"
    )
    result = technical_seo.run(make_crawl(html), default_options)
    hreflang_ids = {rule for rule in rule_ids(result) if "hreflang" in rule}
    assert hreflang_ids == set()


def test_attr_ci_matches_case_preserved_attribute_names():
    # Simulate a parser that preserves attribute-name casing.
    from bs4 import BeautifulSoup

    from openwebquality.checks.common import attr_ci, rel_tokens

    soup = BeautifulSoup("<link rel='alternate' href='https://example.com/'>", "html.parser")
    link = soup.find("link")
    link.attrs = {"rel": "alternate", "hrefLang": "es", "HREF": "https://example.com/es"}
    assert attr_ci(link, "hreflang") == "es"
    assert attr_ci(link, "href") == "https://example.com/es"
    assert rel_tokens(link) == ["alternate"]


# ---------------------------------------------------------------------------
# Social / Meta
# ---------------------------------------------------------------------------

def test_social_meta_good_fixture_is_clean(good_html, default_options):
    result = social_meta.run(make_crawl(good_html), default_options)
    assert result.status == "completed"
    assert result.checks_run == result.checks_total == 13
    assert result.score == 100
    assert result.findings == []


def test_social_meta_flags_missing_og_twitter_and_profiles(default_options):
    html = (
        "<!doctype html><html lang='en'><head><title>Plain</title></head>"
        "<body><h1>Plain page</h1></body></html>"
    )
    result = social_meta.run(make_crawl(html), default_options)
    ids = rule_ids(result)
    assert {
        "social_og_missing",
        "social_og_locale_invalid",
        "social_twitter_card_missing",
        "social_profiles_missing",
    } <= ids
    # Optional identity tags are recommendations and never reduce the score.
    assert "social_fb_app_id_missing" in ids
    assert "social_twitter_site_missing" in ids
    assert result.status == "completed"
    assert result.score == 100 - (9 + 4 + 4 + 4)


def test_social_meta_locale_alternate_and_image_weight(default_options):
    html = (
        "<!doctype html><html lang='en'><head><title>Bilingual</title>"
        "<link rel='alternate' hreflang='en' href='https://example.com/'>"
        "<link rel='alternate' hreflang='es' href='https://example.com/es'>"
        "<meta property='og:title' content='Bilingual'>"
        "<meta property='og:description' content='Bilingual fixture.'>"
        "<meta property='og:type' content='website'>"
        "<meta property='og:url' content='https://example.com/'>"
        "<meta property='og:locale' content='en'>"
        "<meta property='og:image' content='https://example.com/og.png'>"
        "<meta name='twitter:card' content='summary_large_image'>"
        "</head><body><h1>Bilingual</h1>"
        "<a href='https://www.facebook.com/example'>Facebook</a></body></html>"
    )
    heavy = {
        "url": "https://example.com/og.png", "status": 200,
        "content_type": "image/png", "bytes": 987_000,
        "truncated": False, "error": None,
    }
    result = social_meta.run(make_crawl(html, social_image=heavy), default_options)
    ids = rule_ids(result)
    assert "social_og_locale_invalid" in ids  # bare "en" is not en_US form
    assert "social_og_locale_alternate_missing" in ids
    assert "social_og_image_dimensions" in ids
    assert "social_og_image_heavy" in ids
    heavy_finding = next(f for f in result.findings if f.rule_id == "social_og_image_heavy")
    assert heavy_finding.instances[0].evidence["bytes"] == 987_000
    assert "social_sameas_incomplete" in ids


def test_social_meta_unreachable_image_and_partial_without_probe(good_html, default_options):
    unreachable = {
        "url": "https://example.com/assets/og-card.png", "status": 404,
        "content_type": "text/html", "bytes": 1200,
        "truncated": False, "error": None,
    }
    result = social_meta.run(make_crawl(good_html, social_image=unreachable), default_options)
    assert "social_og_image_unreachable" in rule_ids(result)
    assert result.status == "completed"

    no_probe = {"url": None, "status": None, "content_type": None,
                "bytes": None, "truncated": False, "error": None}
    partial = social_meta.run(make_crawl(good_html, social_image=no_probe), default_options)
    assert partial.status == "partial"
    assert partial.checks_run == partial.checks_total - 1
    assert any("NOT_RUN" in note for note in partial.notes)
    overall = compute_overall([partial])
    assert overall.score is None  # partial modules never add points
