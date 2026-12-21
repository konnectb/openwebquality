"""Accessibility checks: static HTML rules across pages plus optional axe-core scan."""

from __future__ import annotations

from ..config import AuditOptions
from ..crawler import CrawlResult
from ..models import ModuleResult
from ..scoring import finalize_module
from .common import FindingCollector, excerpt, html_pages, make_soup

# Rules already covered statically; skip duplicate axe findings.
STATIC_EQUIVALENTS = {"html-has-lang", "image-alt", "label", "link-name", "button-name", "frame-title"}

IMPACT_TO_SEVERITY = {
    "critical": "critical",
    "serious": "high",
    "moderate": "medium",
    "minor": "low",
}


def _has_accessible_name(element) -> bool:
    if element.get("aria-label") or element.get("aria-labelledby") or element.get("title"):
        return True
    if element.get_text(" ", strip=True):
        return True
    return any(image.get("alt") for image in element.find_all("img"))


def run(crawl: CrawlResult, options: AuditOptions) -> ModuleResult:
    collector = FindingCollector("accessibility")
    notes: list[str] = []
    total = 7
    ran = 0
    html = html_pages(crawl.pages)

    if html:
        # 1. Document language
        ran += 1
        for page in html:
            soup = make_soup(page)
            html_tag = soup.find("html")
            lang = str(html_tag.get("lang") or "").strip() if html_tag else ""
            if not lang:
                collector.add(
                    "a11y_html_lang_missing", "medium", "Missing document language",
                    "Screen readers need the page language to pronounce content correctly.",
                    "Add a valid lang attribute to the <html> element, for example lang=\"en\" or lang=\"es\".",
                    page.final_url, {},
                )

        # 2. Image alternatives
        ran += 1
        for page in html:
            soup = make_soup(page)
            missing = [img for img in soup.find_all("img") if img.get("alt") is None]
            if missing:
                collector.add(
                    "a11y_image_alt_missing", "medium", "Images without alt attribute",
                    "Images need alternative text, or alt=\"\" when they are purely decorative.",
                    "Add meaningful alt text or an explicit empty alt for decorative images.",
                    page.final_url, {"count": len(missing),
                                     "samples": [excerpt(str(img.get("src") or ""), 100) for img in missing[:4]]},
                    count=len(missing),
                )

        # 3. Form labels
        ran += 1
        for page in html:
            soup = make_soup(page)
            label_for = {str(label.get("for")) for label in soup.find_all("label", attrs={"for": True})}
            unlabeled = []
            for control in soup.find_all(["input", "select", "textarea"]):
                if control.name == "input":
                    input_type = str(control.get("type") or "text").lower()
                    if input_type in ("hidden", "submit", "button", "reset", "image"):
                        continue
                if control.get("aria-label") or control.get("aria-labelledby") or control.get("title"):
                    continue
                control_id = str(control.get("id") or "")
                if control_id and control_id in label_for:
                    continue
                if control.find_parent("label") is not None:
                    continue
                unlabeled.append(str(control.get("name") or control.get("id") or control.name))
            if unlabeled:
                collector.add(
                    "a11y_form_control_unlabeled", "high", "Form controls without accessible labels",
                    "Users of assistive technology cannot tell what these fields are for.",
                    "Associate every control with a visible <label for> or an aria-label.",
                    page.final_url, {"count": len(unlabeled), "samples": unlabeled[:5]}, count=len(unlabeled),
                )

        # 4. Heading order
        ran += 1
        for page in html:
            soup = make_soup(page)
            levels = [int(tag.name[1]) for tag in soup.find_all(["h1", "h2", "h3", "h4", "h5", "h6"])]
            previous = 0
            skipped = []
            for level in levels:
                if previous == 0:
                    if level > 1:
                        skipped.append(f"h{level} without h1")
                elif level > previous + 1:
                    skipped.append(f"h{previous} → h{level}")
                previous = level
            if skipped:
                collector.add(
                    "a11y_heading_order", "low", "Heading levels skip a level",
                    "Skipped heading levels make document navigation harder for screen-reader users.",
                    "Use headings in order (h1 → h2 → h3) without skipping levels.",
                    page.final_url, {"gaps": skipped[:5]},
                )

        # 5. Link and button names
        ran += 1
        for page in html:
            soup = make_soup(page)
            unnamed = [el for el in soup.find_all(["a", "button"]) if not _has_accessible_name(el)]
            if unnamed:
                collector.add(
                    "a11y_link_name_missing", "medium", "Links or buttons without accessible names",
                    "Links and buttons need text or an accessible label for assistive technology.",
                    "Add descriptive text, aria-label, or visually hidden text to each control.",
                    page.final_url, {"count": len(unnamed)},
                    count=len(unnamed),
                )

        # 6. Iframe titles
        ran += 1
        for page in html:
            soup = make_soup(page)
            untitled = [frame for frame in soup.find_all("iframe") if not str(frame.get("title") or "").strip()]
            if untitled:
                collector.add(
                    "a11y_iframe_title_missing", "low", "Iframes without title",
                    "Frames need a title so users understand what they contain.",
                    "Add a short, descriptive title attribute to each iframe.",
                    page.final_url, {"count": len(untitled)}, count=len(untitled),
                )
    else:
        notes.append("Static accessibility checks: NOT_RUN because no HTML page could be parsed.")

    # 7. axe-core browser scan (main page only)
    axe = crawl.axe or {}
    if axe.get("status") != "ok":
        notes.append(f"axe-core scan: NOT_RUN — {axe.get('reason') or 'browser scan unavailable.'}")
    else:
        ran += 1
        for violation in axe.get("violations") or []:
            rule = str(violation.get("id") or "unknown")
            if rule in STATIC_EQUIVALENTS:
                continue
            severity = IMPACT_TO_SEVERITY.get(str(violation.get("impact") or "moderate"), "medium")
            node_count = int(violation.get("nodeCount") or 0)
            nodes = violation.get("nodes") or []
            instances = [
                {"url": crawl.final_url, "evidence": {"target": node.get("target"), "html": node.get("html"),
                                                       "failure": node.get("failureSummary")}}
                for node in nodes[:6]
            ]
            if not instances:
                instances = [{"url": crawl.final_url, "evidence": {}}]
            collector.add(
                f"a11y_axe_{rule}", severity, f"axe-core: {violation.get('help') or rule}",
                str(violation.get("description") or "Accessibility rule failed in axe-core."),
                "Review the affected elements and apply the guidance from the Deque axe rule.",
                crawl.final_url,
                references=[violation.get("helpUrl")] if violation.get("helpUrl") else None,
                count=max(1, node_count),
                instances=instances,
            )
        notes.append("axe-core scan covers the main page in a desktop viewport only.")

    return finalize_module("accessibility", collector.findings(), checks_total=total, checks_run=ran, notes=notes)
