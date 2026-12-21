"""AI Search Readiness checks.

These checks measure technical readiness: whether AI crawlers can fetch, parse
and quote the content. They do NOT measure citations, rankings or visibility in
AI answers. Real AI visibility requires separate observation with a defined
prompt set and is explicitly out of scope for this module.
"""

from __future__ import annotations

from ..config import AI_BOTS, AuditOptions
from ..crawler import CrawlResult
from ..models import ModuleResult
from ..robots import path_of
from ..scoring import finalize_module
from .common import FindingCollector, html_pages, make_soup, normalize_text, visible_text


def run(crawl: CrawlResult, options: AuditOptions) -> ModuleResult:
    collector = FindingCollector("ai_readiness")
    notes = [
        "Scope: AI search READINESS only (access, parsing and quotable content). "
        "This does not measure citations, rankings or visibility in AI answers.",
        "Live bot probes retry once after transient 429/502/503/504 responses.",
    ]
    total = 0
    ran = 0
    main = crawl.main_page
    html = html_pages([main])
    soup = make_soup(main) if html else None
    served_text = normalize_text(visible_text(soup)) if soup is not None else ""
    path = path_of(main.final_url)

    # 1. robots.txt rules per AI bot
    total += 1
    if crawl.robots_status is None:
        notes.append(f"Bot robots rules: NOT_RUN — {crawl.robots_error or 'robots.txt unavailable.'}")
    else:
        ran += 1
        for bot_name, bot_ua in AI_BOTS.items():
            allowed = crawl.robots.is_allowed(bot_ua, path) if crawl.robots is not None else True
            if not allowed and crawl.robots is not None:
                _rules, matched = crawl.robots.rules_for(bot_ua)
                collector.add(
                    "ai_bot_blocked_by_robots", "high", "AI crawler blocked by robots.txt",
                    "robots.txt disallows this crawler from the audited page, so the content cannot be fetched by it.",
                    "Allow trusted AI crawlers you want to cite your content (for example OAI-SearchBot, "
                    "PerplexityBot, ClaudeBot) with explicit Allow rules, or confirm the block is intentional.",
                    main.final_url,
                    {"bot": bot_name, "matched_agent": matched, "path": path},
                )

    # 2. Live access probe with each bot user agent
    total += 1
    probes = crawl.bot_probes or {}
    allowed_probes = {name: item for name, item in probes.items() if item.get("robots_allowed")}
    answered = {name: item for name, item in allowed_probes.items() if item.get("status") is not None}
    if not answered:
        reason = (
            "no bot probe was allowed by robots.txt"
            if allowed_probes == {} and probes
            else "bot probes did not return an HTTP response"
        )
        notes.append(f"Live bot access probe: NOT_RUN — {reason}.")
        for name, item in probes.items():
            if item.get("error"):
                notes.append(f"{name} probe error: {item['error']}")
    else:
        ran += 1
        for bot_name, item in allowed_probes.items():
            status = item.get("status")
            if status == 429:
                collector.add(
                    "ai_bot_access_failed", "medium", "AI crawler probe was rate-limited (HTTP 429)",
                    "The page is allowed in robots.txt but returned HTTP 429 to a live request with this crawler "
                    "user agent. This can be transient rate limiting or deliberate bot protection. It is not proof "
                    "that the crawler is permanently blocked.",
                    "Review CDN, WAF and rate-limit logs. Allow trusted AI crawlers you want to cite your content "
                    "and re-run the audit later to confirm.",
                    main.final_url, {"bot": bot_name, "status_code": status, "path": path},
                )
            elif status is not None and status >= 400:
                collector.add(
                    "ai_bot_access_failed", "high", "AI crawler received an error response",
                    "The page is allowed in robots.txt but returned an HTTP error to a live bot request.",
                    "Check firewalls, bot protection, rate limiting or CDN rules that block legitimate AI crawlers.",
                    main.final_url, {"bot": bot_name, "status_code": status, "path": path},
                )
            elif item.get("error"):
                notes.append(f"{bot_name} probe error: {item['error']}")

    # 3. llms.txt discovery file (optional, emerging convention)
    total += 1
    llms = crawl.llms or {}
    if llms.get("status") is None:
        notes.append(f"llms.txt check: NOT_RUN — {llms.get('error') or 'llms.txt could not be fetched.'}")
    else:
        ran += 1
        status = int(llms["status"])
        if status in (404, 410):
            collector.add(
                "ai_llms_txt_missing", "info", "No llms.txt file found (optional)",
                "llms.txt is an emerging, optional convention for guiding AI systems to key content. "
                "It is not required and is not an official ranking factor.",
                "Optionally publish /llms.txt (Markdown) with concise links to your most useful pages.",
                llms.get("url", ""), {"status_code": status, "soft_404": llms.get("soft_404", False)},
            )
        elif status >= 400:
            collector.add(
                "ai_llms_txt_unavailable", "info", "llms.txt returned an error status (optional)",
                "The optional llms.txt path exists but did not return HTTP 200.",
                "Return HTTP 200 with Markdown content, or let the path return 404.",
                llms.get("url", ""), {"status_code": status},
            )

    # 4. Served HTML vs JavaScript-rendered content
    total += 1
    rendered = crawl.rendered or {}
    if rendered.get("status") != "ok":
        notes.append(
            f"Served vs rendered content: NOT_RUN — {rendered.get('reason') or 'renderer unavailable.'}"
        )
    else:
        ran += 1
        rendered_text = normalize_text(rendered.get("text") or "")
        served_len = len(served_text)
        rendered_len = len(rendered_text)
        if served_len < 300 and rendered_len > max(300, served_len * 3):
            collector.add(
                "ai_content_requires_javascript", "high", "Main content requires JavaScript",
                "Most AI crawlers do not execute JavaScript. Content that appears only after rendering "
                "may be invisible to them.",
                "Server-render the main copy and key headings in the initial HTML response.",
                main.final_url,
                {"served_text_chars": served_len, "rendered_text_chars": rendered_len,
                 "rendered_final_url": rendered.get("final_url")},
            )

    # 5. Content extractability on served HTML
    total += 1
    if not html:
        notes.append("Content extractability: NOT_RUN — no HTML page could be parsed.")
    else:
        ran += 1
        if len(served_text) < 300:
            collector.add(
                "ai_thin_content", "medium", "Thin server-rendered text content",
                "The served HTML contains very little visible text for crawlers and answer engines to quote.",
                "Add substantive, well-structured copy with clear headings and direct answers on the page.",
                main.final_url, {"served_text_chars": len(served_text)},
            )
        headings = len(soup.find_all(["h2", "h3"])) if soup is not None else 0
        if len(served_text) >= 300 and headings == 0:
            collector.add(
                "ai_weak_heading_structure", "low", "Few section headings for answer extraction",
                "Clear H2/H3 questions and topics help answer engines isolate quotable passages.",
                "Structure content with descriptive H2/H3 headings and short answer-first paragraphs.",
                main.final_url, {"served_text_chars": len(served_text)},
            )

    return finalize_module("ai_readiness", collector.findings(), checks_total=total, checks_run=ran, notes=notes)
