"""Entity identity checks: profile triangulation across declared/visible/sameAs.

Pure over served HTML plus owner-declared profile URLs. Profiles are never
fetched or scraped; only URL shape and cross-source consistency are checked.
"""

from __future__ import annotations

import re
from typing import Any

from ..config import AuditOptions
from ..crawler import CrawlResult, PageData
from ..profiles import (
    HANDLE_PLATFORMS,
    SAMEAS_PLATFORMS,
    ProfileRef,
    classify_profile,
    identities_by_platform,
    parse_declared_profiles,
)
from .common import FindingCollector, attr_ci, make_soup, meta_content, rel_tokens


def _is_absolute_http(url: str) -> bool:
    return url.lower().startswith(("http://", "https://"))


def visible_profile_refs(pages: list[PageData]) -> list[ProfileRef]:
    refs: list[ProfileRef] = []
    for page in pages:
        soup = make_soup(page)
        for anchor in soup.find_all("a"):
            href = str(attr_ci(anchor, "href") or "").strip()
            if not _is_absolute_http(href):
                continue
            ref = classify_profile(href, "visible")
            if ref is not None:
                refs.append(ref)
    return refs


def sameas_profile_refs(same_as_urls: list[str]) -> list[ProfileRef]:
    refs: list[ProfileRef] = []
    for url in same_as_urls:
        ref = classify_profile(url, "sameas")
        if ref is not None:
            refs.append(ref)
    return refs


def _normalize_business_name(name: str) -> str:
    value = re.sub(r"[^a-z0-9 ]", " ", name.lower())
    value = re.sub(r"\s+", " ", value).strip()
    for suffix in (" llc", " inc", " corp", " corporation", " ltd", " company", " co"):
        if value.endswith(suffix):
            value = value[: -len(suffix)].strip()
    return value


def run_entity_checks(
    collector: FindingCollector,
    crawl: CrawlResult,
    html: list[PageData],
    soups: dict[int, Any],
    main: PageData,
    options: AuditOptions,
    same_as_urls: list[str],
    jsonld_entities: list[dict[str, Any]],
) -> int:
    """Run checks 10-13 of Social / Meta. Returns checks run (4)."""
    visible_refs = visible_profile_refs(html)
    sameas_refs = sameas_profile_refs(same_as_urls)
    declared_refs = parse_declared_profiles(options.declared_profiles)
    all_refs = declared_refs + visible_refs + sameas_refs

    # 10. Profile URL shape per platform (declared, visible and sameAs).
    for ref in all_refs:
        if not ref.valid:
            collector.add(
                "social_profile_url_invalid", "low",
                "Profile URL is not a canonical business profile",
                "A share, video, post, group or malformed URL does not identify the "
                "business profile, so platforms cannot reliably match the entity.",
                "Use the canonical profile URL (facebook.com/page, instagram.com/handle, "
                "tiktok.com/@handle, youtube.com/@handle, wa.me/1XXXXXXXXXX, or the "
                "Google Maps place link).",
                crawl.final_url,
                {"platform": ref.platform, "source": ref.source, "url": ref.url,
                 "problems": list(ref.problems)},
            )
        elif ref.noncanonical:
            collector.add(
                "social_profile_url_noncanonical", "info",
                "Profile URL works but is not canonical",
                "Mobile hosts, tracking parameters, legacy or short links still resolve, "
                "but canonical URLs match more reliably across platforms.",
                "Replace it with the canonical https profile URL without tracking parameters.",
                crawl.final_url,
                {"platform": ref.platform, "source": ref.source, "url": ref.url,
                 "notes": list(ref.noncanonical)},
            )

    # 11. Triangulation: declared vs visible vs sameAs must agree.
    declared_ids = identities_by_platform(declared_refs)
    visible_ids = identities_by_platform(visible_refs)
    sameas_ids = identities_by_platform(sameas_refs)
    for platform in sorted(set(declared_ids) | set(visible_ids) | set(sameas_ids)):
        sources = {
            "declared": sorted(declared_ids.get(platform, set())),
            "visible": sorted(visible_ids.get(platform, set())),
            "sameas": sorted(sameas_ids.get(platform, set())),
        }
        distinct = {value for values in sources.values() for value in values}
        if len(distinct) > 1:
            collector.add(
                "social_profile_mismatch", "medium",
                "Profile identity disagrees across sources",
                "Declared profiles, visible links and schema sameAs point to different "
                "accounts on the same platform, splitting the business entity.",
                "Pick the one official account per platform and use its canonical URL "
                "in the site footer, sameAs and your declared profile list.",
                crawl.final_url, {"platform": platform, **sources},
            )
            continue
        if platform in declared_ids:
            missing = []
            if platform not in visible_ids:
                missing.append("visible_link")
            if platform in SAMEAS_PLATFORMS and platform not in sameas_ids:
                missing.append("sameas")
            if missing:
                collector.add(
                    "social_profile_not_connected", "low",
                    "Declared profile is not connected on the site",
                    "The owner declared this profile, but the site does not link it "
                    "visibly and/or does not declare it in schema sameAs, so search "
                    "and social platforms cannot confirm it belongs to the business.",
                    "Add the profile link to the site (footer/contact) and the same "
                    "canonical URL to sameAs (WhatsApp needs the visible link only).",
                    crawl.final_url,
                    {"platform": platform, "missing": missing,
                     "declared": sources["declared"]},
                )
        elif declared_refs and (platform in visible_ids or platform in sameas_ids):
            collector.add(
                "social_profile_undeclared", "info",
                "Site links a profile the owner did not declare",
                "The site connects a platform that is absent from the declared "
                "profile list; confirm it is official and declare it.",
                "Add it to the declared profiles (owq.toml / --profile) or remove "
                "the link if it is not an official account.",
                crawl.final_url, {"platform": platform, **sources},
            )
        elif (
            not declared_refs
            and platform in visible_ids
            and platform in SAMEAS_PLATFORMS
            and platform not in sameas_ids
        ):
            collector.add(
                "social_profile_not_connected", "info",
                "Visible profile is missing from sameAs",
                "A visible profile link is not declared in schema sameAs, so entity "
                "matching relies on guessing.",
                "Copy the canonical profile URL into sameAs in the business JSON-LD.",
                crawl.final_url,
                {"platform": platform, "missing": ["sameas"], "visible": sources["visible"]},
            )

    # 12. Same handle across handle-based platforms (recommendation).
    handles: dict[str, str] = {}
    for ref in all_refs:
        if ref.valid and ref.handle and ref.platform in HANDLE_PLATFORMS:
            handles.setdefault(ref.platform, ref.handle.lower())
    if len(handles) >= 2 and len(set(handles.values())) > 1:
        collector.add(
            "social_handle_inconsistent", "info",
            "Handles differ across platforms",
            "Using the same handle everywhere makes the business easier to find and "
            "recognize. Different handles can be legitimate; this never reduces the score.",
            "Where the platform allows it, align handles to one brand handle.",
            crawl.final_url, {"handles": handles},
        )

    # 13. Business entity identity: schema name/logo, og:site_name, favicon.
    business_types = {
        "Organization", "LocalBusiness", "ProfessionalService", "Store",
        "Corporation", "NGO", "EducationalOrganization", "MedicalOrganization",
    }
    entities: list[dict[str, Any]] = []
    for entity in jsonld_entities:
        raw = entity.get("@type")
        types = [raw] if isinstance(raw, str) else raw if isinstance(raw, list) else []
        type_names = {str(item) for item in types}
        if business_types & type_names or any(
            name.endswith(("LocalBusiness", "Service")) for name in type_names
        ):
            entities.append(entity)
    site_name = meta_content(soups[id(main)], "og:site_name")
    schema_names = {
        _normalize_business_name(str(entity.get("name")))
        for entity in entities
        if isinstance(entity.get("name"), str) and entity.get("name")
    }
    if site_name and schema_names and _normalize_business_name(site_name) not in schema_names:
        collector.add(
            "social_entity_name_mismatch", "low",
            "Business name differs between og:site_name and schema",
            "Share previews and structured data should name the same business; "
            "different names split entity matching.",
            "Use one business name in og:site_name and Organization/business JSON-LD "
            "(legal suffixes such as LLC are ignored).",
            crawl.final_url,
            {"og_site_name": site_name, "schema_names": sorted(schema_names)},
        )
    if entities and not any(entity.get("logo") for entity in entities):
        collector.add(
            "social_entity_logo_missing", "info",
            "Business schema has no logo",
            "A logo in Organization/business JSON-LD helps search and social "
            "platforms show the right brand mark.",
            "Add logo with an absolute URL to the business JSON-LD.",
            crawl.final_url, {},
        )
    has_favicon = any(
        "icon" in rel_tokens(link)
        for page in html
        for link in soups[id(page)].find_all("link")
    )
    if not has_favicon:
        collector.add(
            "social_favicon_missing", "info",
            "No favicon declared",
            "A favicon is the small brand mark shown in tabs, bookmarks and some "
            "search/social surfaces.",
            'Add a favicon link (rel="icon") with a square brand image.',
            crawl.final_url, {},
        )
    return 4
