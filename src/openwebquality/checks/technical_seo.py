"""Technical SEO checks on served HTML and HTTP responses."""

from __future__ import annotations

from urllib.parse import urljoin

from ..config import AuditOptions
from ..crawler import CrawlResult
from ..models import ModuleResult
from ..scoring import finalize_module
from ..security import origin_of
from .common import FindingCollector, attr_ci, excerpt, html_pages, make_soup, rel_tokens

VALID_LANG_PREFIXES = {
    "ar", "bg", "ca", "cs", "da", "de", "el", "en", "es", "et", "fa", "fi", "fr", "he", "hi",
    "hr", "hu", "id", "it", "ja", "ko", "lt", "lv", "ms", "nl", "no", "pl", "pt", "ro", "ru",
    "sk", "sl", "sr", "sv", "th", "tr", "uk", "vi", "zh",
}


def _is_valid_hreflang(value: str) -> bool:
    if value == "x-default":
        return True
    primary = value.split("-")[0].lower()
    return primary in VALID_LANG_PREFIXES or primary == "zh"


def run(crawl: CrawlResult, options: AuditOptions) -> ModuleResult:
    collector = FindingCollector("technical_seo")
    notes: list[str] = []
    total = 0
    ran = 0
    pages = crawl.pages
    html = html_pages(pages)

    # 1. HTTP status
    total += 1
    ran += 1
    for page in pages:
        if page.error:
            collector.add(
                "seo_page_fetch_error", "critical", "Page could not be fetched",
                "The page did not return a usable HTTP response.",
                "Confirm the URL is reachable and returns a stable HTML response.",
                page.requested_url, {"error": page.error},
            )
        elif page.status_code >= 500:
            collector.add(
                "seo_http_server_error", "critical", "Server error (5xx)",
                "Search engines and AI crawlers cannot index a page that returns a server error.",
                "Fix the server error so the page returns HTTP 200.",
                page.requested_url, {"status_code": page.status_code},
            )
        elif page.status_code >= 400:
            collector.add(
                "seo_http_client_error", "high", "Client error (4xx)",
                "The page returns an error status and cannot be indexed.",
                "Return HTTP 200 for indexable pages, or redirect/remove the broken URL.",
                page.requested_url, {"status_code": page.status_code},
            )

    # 2. Title
    total += 1
    if html:
        ran += 1
        for page in html:
            soup = make_soup(page)
            title_tag = soup.find("title")
            title = title_tag.get_text(" ", strip=True) if title_tag else ""
            if not title:
                collector.add(
                    "seo_title_missing", "high", "Missing page title",
                    "Every indexable page needs a unique, descriptive title.",
                    "Add a concise <title> that describes the page and the business.",
                    page.final_url, {},
                    references=["https://developers.google.com/search/docs/appearance/title-link"],
                )
            elif len(title) > 65:
                collector.add(
                    "seo_title_too_long", "low", "Title may be truncated in search results",
                    "Long titles are often cut in search and answer-engine result cards.",
                    "Shorten the title to roughly 60 characters and keep the main topic first.",
                    page.final_url, {"length": len(title), "excerpt": excerpt(title)},
                )
    else:
        notes.append("Title check: NOT_RUN because no HTML page could be parsed.")

    # 3. Meta description
    total += 1
    if html:
        ran += 1
        for page in html:
            soup = make_soup(page)
            meta = soup.find("meta", attrs={"name": lambda value: value and value.lower() == "description"})
            description = (meta.get("content") or "").strip() if meta else ""
            if not description:
                collector.add(
                    "seo_meta_description_missing", "medium", "Missing meta description",
                    "A meta description helps search and answer engines summarize the page.",
                    "Add a unique meta description that explains the offer and the audience.",
                    page.final_url, {},
                )
            elif len(description) > 165:
                collector.add(
                    "seo_meta_description_too_long", "low", "Meta description may be truncated",
                    "Very long descriptions are usually cut in result snippets.",
                    "Shorten the description to roughly 150–160 characters.",
                    page.final_url, {"length": len(description), "excerpt": excerpt(description)},
                )
    else:
        notes.append("Meta description check: NOT_RUN because no HTML page could be parsed.")

    # 4. Heading structure (H1)
    total += 1
    if html:
        ran += 1
        for page in html:
            soup = make_soup(page)
            h1s = soup.find_all("h1")
            if len(h1s) == 0:
                collector.add(
                    "seo_h1_missing", "high", "Missing H1 heading",
                    "A clear H1 gives users and crawlers the main topic of the page.",
                    "Add one visible, descriptive H1 that matches search intent.",
                    page.final_url, {},
                )
            elif len(h1s) > 1:
                collector.add(
                    "seo_multiple_h1", "medium", "Multiple H1 headings",
                    "Several H1 elements can blur the main topic of the page.",
                    "Keep one primary H1 and use H2/H3 for sections.",
                    page.final_url, {"count": len(h1s), "texts": [excerpt(t.get_text(" ", strip=True), 80) for t in h1s[:4]]},
                )
    else:
        notes.append("Heading check: NOT_RUN because no HTML page could be parsed.")

    # 5. Canonical
    total += 1
    if html:
        ran += 1
        for page in html:
            soup = make_soup(page)
            canonicals = [
                link for link in soup.find_all("link")
                if attr_ci(link, "href")
                and "canonical" in rel_tokens(link)
            ]
            if not canonicals:
                collector.add(
                    "seo_canonical_missing", "medium", "Missing canonical URL",
                    "A canonical URL tells search engines which URL should be indexed.",
                    "Add <link rel=\"canonical\" href=\"https://...\"> with an absolute URL.",
                    page.final_url, {},
                )
                continue
            if len(canonicals) > 1:
                collector.add(
                    "seo_canonical_multiple", "medium", "Multiple canonical tags",
                    "Conflicting canonical tags can make indexing unpredictable.",
                    "Keep exactly one canonical link per page.",
                    page.final_url, {"count": len(canonicals)},
                )
            href = str(attr_ci(canonicals[0], "href") or "").strip()
            if not href.lower().startswith(("http://", "https://")):
                collector.add(
                    "seo_canonical_not_absolute", "medium", "Canonical URL is not absolute",
                    "Relative canonicals can be misread across hosts, protocols or locales.",
                    "Use a full absolute canonical URL.",
                    page.final_url, {"href": excerpt(href)},
                )
                continue
            canonical = urljoin(page.final_url, href)
            if origin_of(canonical) != origin_of(page.final_url):
                collector.add(
                    "seo_canonical_cross_origin", "medium", "Canonical points to another origin",
                    "A canonical pointing to a different domain can remove this page from the index.",
                    "Point the canonical to the preferred URL on the same site, or confirm the cross-domain intent.",
                    page.final_url, {"canonical": canonical},
                )
    else:
        notes.append("Canonical check: NOT_RUN because no HTML page could be parsed.")

    # 6. Hreflang
    total += 1
    if html:
        ran += 1
        for page in html:
            soup = make_soup(page)
            alternates = []
            for link in soup.find_all("link"):
                if not attr_ci(link, "href"):
                    continue
                rels = rel_tokens(link)
                # Attribute names are case-insensitive; frameworks such as
                # Next.js may emit camelCase hrefLang in served markup.
                if "alternate" in rels and attr_ci(link, "hreflang"):
                    alternates.append(link)
            if not alternates:
                continue
            codes: list[str] = []
            self_referencing = False
            has_x_default = False
            relative_found = False
            invalid_code_found = False
            page_clean = page.final_url.split("#", 1)[0].rstrip("/")
            for link in alternates:
                code = str(attr_ci(link, "hreflang") or "").strip().lower()
                href = str(attr_ci(link, "href") or "").strip()
                if not code or not _is_valid_hreflang(code):
                    invalid_code_found = True
                if code == "x-default":
                    has_x_default = True
                if code in codes and code != "x-default":
                    collector.add(
                        "seo_hreflang_duplicate", "low", "Duplicate hreflang language code",
                        "Duplicate language codes make alternate URL selection ambiguous.",
                        "Keep one URL per language/region code.",
                        page.final_url, {"code": code},
                    )
                codes.append(code)
                if not href.lower().startswith(("http://", "https://")):
                    relative_found = True
                full = urljoin(page.final_url, href).split("#", 1)[0].rstrip("/")
                if full == page_clean:
                    self_referencing = True
            if relative_found:
                collector.add(
                    "seo_hreflang_relative", "medium", "Hreflang URL is not absolute",
                    "Hreflang values must be absolute, mutually reachable URLs.",
                    "Use full absolute URLs for every hreflang alternate.",
                    page.final_url, {"hreflang_count": len(alternates)},
                )
            if invalid_code_found:
                collector.add(
                    "seo_hreflang_invalid_code", "low", "Unrecognized hreflang code",
                    "Invalid language codes are ignored by crawlers.",
                    "Use valid BCP 47 codes such as en, es, en-US or x-default.",
                    page.final_url, {},
                )
            if not self_referencing:
                collector.add(
                    "seo_hreflang_no_self", "low", "Hreflang set is not self-referencing",
                    "Each page in an hreflang cluster should reference itself.",
                    "Add the current page URL to its own hreflang list.",
                    page.final_url, {},
                )
            if not has_x_default:
                collector.add(
                    "seo_hreflang_no_x_default", "low", "Missing x-default hreflang",
                    "x-default tells crawlers which page to use for unmatched languages.",
                    "Add an x-default alternate (usually the English or default page).",
                    page.final_url, {},
                )
    else:
        notes.append("Hreflang check: NOT_RUN because no HTML page could be parsed.")

    # 7. Indexability (noindex)
    total += 1
    if html:
        ran += 1
        for page in html:
            soup = make_soup(page)
            noindex = False
            for meta in soup.find_all("meta"):
                name = str(meta.get("name") or "").lower()
                if name == "robots":
                    content = str(meta.get("content") or "").lower()
                    if "noindex" in content or "none" in content:
                        noindex = True
            x_robots = (page.header("x-robots-tag") or "").lower()
            if "noindex" in x_robots:
                noindex = True
            if noindex:
                collector.add(
                    "seo_noindex", "high", "Page is marked noindex",
                    "Search engines are asked not to index this page.",
                    "Remove noindex from indexable pages; keep it on staging and private pages.",
                    page.final_url, {"x_robots_tag": page.header("x-robots-tag")},
                )
    else:
        notes.append("Noindex check: NOT_RUN because no HTML page could be parsed.")

    # 8. robots.txt
    total += 1
    robots = crawl.robots or None
    if crawl.robots_status is None:
        notes.append(f"robots.txt check: NOT_RUN — {crawl.robots_error or 'robots.txt could not be fetched.'}")
    else:
        ran += 1
        if crawl.robots_status == 200:
            if robots is not None and robots.sitemaps:
                pass
        else:
            severity = "medium" if crawl.robots_status in (404, 410) else "low"
            collector.add(
                "seo_robots_unavailable", severity, "robots.txt is missing or unavailable",
                "robots.txt communicates crawl rules and sitemap location to crawlers.",
                "Serve a valid /robots.txt with HTTP 200 and declare your sitemap.",
                crawl.robots_url, {"status_code": crawl.robots_status},
            )

    # 9. Sitemap
    total += 1
    sitemap = crawl.sitemap or {}
    if sitemap.get("status") is None:
        notes.append(f"Sitemap check: NOT_RUN — {sitemap.get('error') or 'sitemap could not be fetched.'}")
    else:
        ran += 1
        status = int(sitemap["status"])
        if status >= 400:
            if sitemap.get("in_robots"):
                collector.add(
                    "seo_sitemap_broken", "medium", "Sitemap declared in robots.txt is unreachable",
                    "robots.txt points to a sitemap that does not return HTTP 200.",
                    "Publish the sitemap at the declared URL or remove the stale Sitemap line.",
                    sitemap.get("url", ""), {"status_code": status, "source": sitemap.get("source")},
                )
            else:
                collector.add(
                    "seo_sitemap_missing", "low", "No XML sitemap found",
                    "A sitemap helps crawlers discover important pages.",
                    "Generate /sitemap.xml with canonical URLs and list it in robots.txt.",
                    sitemap.get("url", ""), {"status_code": status},
                )

    # 10. Internal links
    total += 1
    links = crawl.internal_links or {}
    if not links.get("available", False):
        notes.append("Internal link check: NOT_RUN — main page was unavailable.")
    elif links.get("total", 0) > 0 and links.get("checked", 0) == 0:
        notes.append("Internal link check: NOT_RUN — no internal links were checked (check_links=0).")
    else:
        ran += 1
        if links.get("broken_count", 0) > 0:
            collector.add(
                "seo_broken_internal_links", "high", "Broken internal links",
                "Internal links that return 4xx/5xx or fail waste crawl budget and hurt users.",
                "Update or remove the broken links, or restore the target pages.",
                crawl.final_url,
                count=links.get("broken_count", 0),
                instances=[
                    {"url": item.get("url", ""), "evidence": {"status_code": item.get("status"), "error": item.get("error")}}
                    for item in links.get("broken", [])
                ],
            )
        if links.get("truncated"):
            notes.append(
                f"Internal link check covered {links.get('checked')} of {links.get('total')} "
                "same-origin links (bounded by --check-links)."
            )
        if links.get("skipped_by_robots"):
            notes.append(f"Skipped {links.get('skipped_by_robots')} internal link(s) disallowed by robots.txt.")

    return finalize_module(
        "technical_seo", collector.findings(), checks_total=total, checks_run=ran, notes=notes
    )
