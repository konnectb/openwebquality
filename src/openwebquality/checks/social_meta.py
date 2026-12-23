"""Social / Meta sharing checks: Open Graph, Twitter/X cards and profile identity.

Pure over ``CrawlResult`` like every check module. The single network probe
(the main page ``og:image`` fetch, for reachability and byte weight) lives in
the crawler and arrives as ``crawl.social_image`` evidence.
"""

from __future__ import annotations

import json
import re
from typing import Any
from urllib.parse import urljoin, urlsplit

from ..config import AuditOptions
from ..crawler import CrawlResult, PageData
from ..models import ModuleResult
from ..scoring import finalize_module
from ..security import origin_of
from .common import (
    FindingCollector,
    attr_ci,
    excerpt,
    html_pages,
    make_soup,
    meta_content,
    meta_contents,
    rel_tokens,
)

OG_REQUIRED = ("og:title", "og:description", "og:type", "og:url", "og:image")
TWITTER_CARDS = {"summary", "summary_large_image", "app", "player"}
LOCALE_RE = re.compile(r"^[a-z]{2,3}_[A-Z0-9]{2,3}$")
TWITTER_HANDLE_RE = re.compile(r"^@[A-Za-z0-9_]{1,15}$")
SOCIAL_HOSTS = (
    "facebook.com",
    "instagram.com",
    "x.com",
    "twitter.com",
    "linkedin.com",
    "youtube.com",
    "tiktok.com",
)
# Share images above this size slow down previews on mobile connections and
# messaging apps; 1200x630 compressed well usually stays far below it.
OG_IMAGE_HEAVY_BYTES = 500_000
OG_IMAGE_MIN_WIDTH = 600
OG_IMAGE_MIN_HEIGHT = 315

REFERENCES_OG = ["https://ogp.me/"]
REFERENCES_FACEBOOK = ["https://developers.facebook.com/docs/sharing/webmasters/"]
REFERENCES_TWITTER = ["https://developer.x.com/en/docs/x-for-websites/cards/overview/abouts-cards"]


def _is_absolute_http(url: str) -> bool:
    return url.lower().startswith(("http://", "https://"))


def _hreflang_codes(soup: Any) -> list[str]:
    codes: list[str] = []
    for link in soup.find_all("link"):
        if not attr_ci(link, "href"):
            continue
        if "alternate" in rel_tokens(link) and attr_ci(link, "hreflang"):
            codes.append(str(attr_ci(link, "hreflang")).strip().lower())
    return codes


def _jsonld_entities(page: PageData) -> list[dict[str, Any]]:
    soup = make_soup(page)
    entities: list[dict[str, Any]] = []

    def flatten(payload: Any) -> None:
        if isinstance(payload, list):
            for item in payload:
                flatten(item)
        elif isinstance(payload, dict):
            graph = payload.get("@graph")
            if isinstance(graph, list):
                for item in graph:
                    flatten(item)
            entities.append(payload)

    for script in soup.find_all("script"):
        if str(attr_ci(script, "type") or "").lower().strip() != "application/ld+json":
            continue
        text = script.string if script.string is not None else script.get_text()
        if not text or not text.strip():
            continue
        try:
            flatten(json.loads(text))
        except json.JSONDecodeError:
            continue  # The structured-data module reports invalid JSON-LD.
    return entities


def _same_as_urls(pages: list[PageData]) -> list[str]:
    urls: list[str] = []
    for page in pages:
        for entity in _jsonld_entities(page):
            raw = entity.get("sameAs")
            values = raw if isinstance(raw, list) else [raw]
            for value in values:
                if isinstance(value, str) and value.strip():
                    urls.append(value.strip())
    return urls


def _social_link_urls(pages: list[PageData]) -> list[str]:
    urls: list[str] = []
    for page in pages:
        soup = make_soup(page)
        for anchor in soup.find_all("a"):
            href = str(attr_ci(anchor, "href") or "").strip()
            if not _is_absolute_http(href):
                continue
            host = (urlsplit(href).hostname or "").lower()
            if any(host == social or host.endswith("." + social) for social in SOCIAL_HOSTS):
                urls.append(href)
    return urls


def run(crawl: CrawlResult, options: AuditOptions) -> ModuleResult:
    collector = FindingCollector("social_meta")
    notes: list[str] = []
    total = 9
    ran = 0
    html = html_pages(crawl.pages)
    if not html:
        notes.append("No HTML page could be parsed; social/Meta checks were not run.")
        return finalize_module("social_meta", [], checks_total=total, checks_run=0, notes=notes)

    soups = {id(page): make_soup(page) for page in html}

    # 1. Required Open Graph properties
    ran += 1
    for page in html:
        soup = soups[id(page)]
        missing = [key for key in OG_REQUIRED if not meta_content(soup, key)]
        if missing:
            collector.add(
                "social_og_missing", "medium", "Missing Open Graph properties",
                "Without complete Open Graph tags, Facebook, Instagram, WhatsApp and other "
                "apps guess the title, description and image when the page is shared.",
                "Add og:title, og:description, og:type, og:url and og:image with absolute URLs.",
                page.final_url, {"missing": missing},
                references=REFERENCES_OG,
            )

    # 2. og:url absolute and on the same origin
    ran += 1
    for page in html:
        og_url = meta_content(soups[id(page)], "og:url")
        if not og_url:
            continue
        if not _is_absolute_http(og_url):
            collector.add(
                "social_og_url_invalid", "low", "og:url is not absolute",
                "Sharing crawlers expect a full absolute og:url; relative values are ignored "
                "or resolved unpredictably.",
                "Use the canonical absolute URL in og:url.",
                page.final_url, {"og_url": excerpt(og_url)},
                references=REFERENCES_OG,
            )
        elif origin_of(urljoin(page.final_url, og_url)) != origin_of(page.final_url):
            collector.add(
                "social_og_url_invalid", "low", "og:url points to another origin",
                "An og:url on a different domain splits share counts and identity from the page.",
                "Point og:url to the canonical URL on this site, or confirm the cross-domain intent.",
                page.final_url, {"og_url": og_url},
                references=REFERENCES_OG,
            )

    # 3. og:locale format and agreement with <html lang>
    ran += 1
    for page in html:
        soup = soups[id(page)]
        locale = meta_content(soup, "og:locale")
        html_tag = soup.find("html")
        lang = str(attr_ci(html_tag, "lang") or "").strip().lower() if html_tag else ""
        if not locale:
            collector.add(
                "social_og_locale_invalid", "low", "Missing og:locale",
                "Without og:locale, Meta platforms guess the language of the shared page.",
                "Add og:locale in language_TERRITORY form, for example en_US or es_ES.",
                page.final_url, {"html_lang": lang or None},
                references=REFERENCES_FACEBOOK,
            )
        elif not LOCALE_RE.match(locale):
            collector.add(
                "social_og_locale_invalid", "low", "og:locale is not in language_TERRITORY form",
                "Meta expects values such as en_US or es_ES; a bare language code can be ignored.",
                "Use the full locale form, for example en_US or es_ES.",
                page.final_url, {"og_locale": locale},
                references=REFERENCES_FACEBOOK,
            )
        elif lang and locale.split("_")[0].lower() != lang.split("-")[0]:
            collector.add(
                "social_og_locale_invalid", "low", "og:locale language disagrees with html lang",
                "The declared share locale and the page language should describe the same content.",
                "Align og:locale with the page language, or fix the html lang attribute.",
                page.final_url, {"og_locale": locale, "html_lang": lang},
                references=REFERENCES_FACEBOOK,
            )

    # 4. og:locale:alternate for multilingual pages
    ran += 1
    for page in html:
        soup = soups[id(page)]
        languages = {code.split("-")[0] for code in _hreflang_codes(soup) if code != "x-default"}
        if len(languages) < 2:
            continue
        alternates = meta_contents(soup, "og:locale:alternate")
        alternate_languages = {value.split("_")[0].lower() for value in alternates if "_" in value}
        locale = meta_content(soup, "og:locale")
        own_language = locale.split("_")[0].lower() if "_" in locale else ""
        expected = languages - {own_language}
        if not expected.issubset(alternate_languages):
            collector.add(
                "social_og_locale_alternate_missing", "low",
                "Multilingual page without matching og:locale:alternate",
                "Hreflang declares several languages, but Meta is not told the alternate "
                "locales, so shares can render in the wrong language.",
                "Add one og:locale:alternate per additional language, for example es_ES "
                "next to an en_US og:locale.",
                page.final_url,
                {
                    "hreflang_languages": sorted(languages),
                    "og_locale": locale or None,
                    "og_locale_alternate": alternates,
                },
                references=REFERENCES_FACEBOOK,
            )

    # 5. Declared og:image dimensions
    ran += 1
    for page in html:
        soup = soups[id(page)]
        if not meta_content(soup, "og:image"):
            continue
        width_raw = meta_content(soup, "og:image:width")
        height_raw = meta_content(soup, "og:image:height")
        try:
            width = int(width_raw) if width_raw else 0
            height = int(height_raw) if height_raw else 0
        except ValueError:
            width = height = 0
        if not width or not height:
            collector.add(
                "social_og_image_dimensions", "low", "og:image dimensions are not declared",
                "Declared dimensions let sharing crawlers reserve the right preview size "
                "without downloading and measuring the image first.",
                "Add og:image:width and og:image:height matching the real image "
                "(1200x630 is the recommended share size).",
                page.final_url,
                {"og_image_width": width_raw or None, "og_image_height": height_raw or None},
                references=REFERENCES_FACEBOOK,
            )
        elif width < OG_IMAGE_MIN_WIDTH or height < OG_IMAGE_MIN_HEIGHT:
            collector.add(
                "social_og_image_dimensions", "low", "Declared og:image is below the recommended size",
                "Small share images render as tiny thumbnails or are skipped by some platforms.",
                "Use a share image of at least 600x315, ideally 1200x630, and declare its size.",
                page.final_url, {"og_image_width": width, "og_image_height": height},
                references=REFERENCES_FACEBOOK,
            )

    # 6. og:image reachability and weight (crawler probe of the main page image)
    main = html[0]
    main_og_image = meta_content(soups[id(main)], "og:image")
    probe = crawl.social_image or {}
    if not main_og_image:
        ran += 1
        notes.append("og:image probe: nothing to fetch because the main page declares no og:image.")
    elif probe.get("status") is None and not probe.get("error"):
        notes.append("og:image probe: NOT_RUN because no probe evidence was collected.")
    else:
        ran += 1
        status = probe.get("status")
        content_type = str(probe.get("content_type") or "").lower()
        if probe.get("error") or (isinstance(status, int) and status >= 400):
            collector.add(
                "social_og_image_unreachable", "medium", "og:image could not be fetched",
                "Sharing crawlers that cannot download the share image fall back to no image "
                "or an unrelated page image.",
                "Serve og:image with HTTP 200 from a public absolute URL.",
                main.final_url,
                {
                    "og_image": probe.get("url") or main_og_image,
                    "status_code": status,
                    "error": probe.get("error"),
                },
                references=REFERENCES_FACEBOOK,
            )
        elif content_type and not content_type.startswith("image/"):
            collector.add(
                "social_og_image_unreachable", "medium", "og:image does not return an image",
                "The og:image URL returns a non-image content type, so previews cannot use it.",
                "Point og:image to a real image file served as image/*.",
                main.final_url,
                {"og_image": probe.get("url") or main_og_image, "content_type": content_type},
                references=REFERENCES_FACEBOOK,
            )
        byte_count = probe.get("bytes")
        if isinstance(byte_count, int) and byte_count > OG_IMAGE_HEAVY_BYTES:
            collector.add(
                "social_og_image_heavy", "low", "og:image is heavy for sharing",
                "Heavy share images load slowly in Facebook, Instagram and WhatsApp previews, "
                "especially on mobile connections.",
                "Compress the share image (1200x630, ideally under 300 KB) without changing its URL shape.",
                main.final_url,
                {
                    "og_image": probe.get("url") or main_og_image,
                    "bytes": byte_count,
                    "truncated": bool(probe.get("truncated")),
                },
                references=REFERENCES_FACEBOOK,
            )

    # 7. Twitter/X card
    ran += 1
    for page in html:
        soup = soups[id(page)]
        card = meta_content(soup, "twitter:card").lower()
        if card not in TWITTER_CARDS:
            collector.add(
                "social_twitter_card_missing", "low", "Missing or invalid twitter:card",
                "Without a valid twitter:card, X/Twitter shares fall back to a plain link "
                "instead of a rich preview.",
                "Add twitter:card with summary_large_image (or summary) plus title, "
                "description and image, or rely on complete Open Graph tags as fallback.",
                page.final_url, {"twitter_card": card or None},
                references=REFERENCES_TWITTER,
            )
            continue
        missing = []
        for twitter_key, og_key in (
            ("twitter:title", "og:title"),
            ("twitter:description", "og:description"),
            ("twitter:image", "og:image"),
        ):
            if not meta_content(soup, twitter_key) and not meta_content(soup, og_key):
                missing.append(twitter_key)
        if missing:
            collector.add(
                "social_twitter_card_missing", "low", "Twitter card fields have no fallback",
                "The card type is declared but its title, description or image is missing "
                "from both Twitter and Open Graph tags.",
                "Add the missing twitter:* tags or complete the Open Graph equivalents.",
                page.final_url, {"missing": missing},
                references=REFERENCES_TWITTER,
            )

    # 8. Platform identity tags: twitter:site and fb:app_id (recommendations)
    ran += 1
    for page in html:
        soup = soups[id(page)]
        site = meta_content(soup, "twitter:site")
        if not site:
            collector.add(
                "social_twitter_site_missing", "info", "No twitter:site handle declared",
                "twitter:site attributes shares to the business X/Twitter account.",
                "Add twitter:site with the business handle, for example @yourbusiness.",
                page.final_url, {},
                references=REFERENCES_TWITTER,
            )
        elif not TWITTER_HANDLE_RE.match(site):
            collector.add(
                "social_twitter_site_missing", "info", "twitter:site is not a valid handle",
                "twitter:site should be a single @handle; other values are ignored.",
                "Use the business handle in @name form.",
                page.final_url, {"twitter_site": excerpt(site)},
                references=REFERENCES_TWITTER,
            )
        app_id = meta_content(soup, "fb:app_id")
        if not app_id:
            collector.add(
                "social_fb_app_id_missing", "info", "No fb:app_id declared",
                "fb:app_id connects shares to a Meta app for insights and moderation tooling. "
                "It is optional and not required for previews to render.",
                "Add fb:app_id only if the business has a Meta app; never invent one.",
                page.final_url, {},
                references=REFERENCES_FACEBOOK,
            )
        elif not app_id.isdigit():
            collector.add(
                "social_fb_app_id_invalid", "low", "fb:app_id is not numeric",
                "Meta app IDs are numeric; a non-numeric fb:app_id is ignored or misattributed.",
                "Use the numeric app ID from the Meta app dashboard, or remove the tag.",
                page.final_url, {"fb_app_id": excerpt(app_id)},
                references=REFERENCES_FACEBOOK,
            )

    # 9. Social profile identity: schema sameAs and visible profile links
    ran += 1
    same_as = _same_as_urls(html)
    social_links = _social_link_urls(html)
    invalid_same_as = [url for url in same_as if not url.lower().startswith("https://")]
    if invalid_same_as:
        collector.add(
            "social_sameas_invalid", "low", "sameAs contains non-HTTPS profile URLs",
            "Profile identity links should be canonical HTTPS URLs so search and social "
            "platforms can match the business entity.",
            "Use the full https:// profile URL for every sameAs entry.",
            crawl.final_url, {"invalid_same_as": invalid_same_as[:6]},
        )
    if not same_as and not social_links:
        collector.add(
            "social_profiles_missing", "low", "No social profiles declared or linked",
            "Neither schema sameAs nor visible links connect this site to its Facebook, "
            "Instagram or other social profiles.",
            "Link the official profiles from the site and list the same URLs in "
            "Organization/ProfessionalService sameAs.",
            crawl.final_url, {},
        )
    elif social_links and not same_as:
        collector.add(
            "social_sameas_incomplete", "info", "Social links are not declared in sameAs",
            "Visible profile links exist, but structured data does not declare them, "
            "so entity matching relies on guessing.",
            "Copy the official profile URLs into sameAs in the business JSON-LD.",
            crawl.final_url, {"social_links": social_links[:6]},
        )

    return finalize_module(
        "social_meta", collector.findings(), checks_total=total, checks_run=ran, notes=notes
    )
