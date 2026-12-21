"""Structured data (JSON-LD) validation."""

from __future__ import annotations

import json
from typing import Any

from ..config import AuditOptions
from ..crawler import CrawlResult, PageData
from ..models import ModuleResult
from ..scoring import finalize_module
from ..security import origin_of
from .common import FindingCollector, excerpt, html_pages, make_soup

RECOMMENDED_BUSINESS_TYPES = {
    "LocalBusiness", "Store", "ProfessionalService", "LegalService", "AccountingService",
    "FinancialService", "RealEstateAgent", "HomeAndConstructionBusiness", "MedicalBusiness",
    "FoodEstablishment", "AutomotiveBusiness", "SportsActivityLocation", "HealthAndBeautyBusiness",
    "EntertainmentBusiness", "LodgingBusiness", "TravelAgency", "EmploymentAgency",
}

REQUIRED_FIELDS = {
    "WebSite": ("name", "url"),
    "Organization": ("name", "url"),
    "LocalBusiness": ("name", "address"),
    "ProfessionalService": ("name", "address"),
}


def _types_of(entity: dict[str, Any]) -> list[str]:
    raw = entity.get("@type")
    if isinstance(raw, str):
        return [raw]
    if isinstance(raw, list):
        return [str(item) for item in raw if isinstance(item, str)]
    return []


def _flatten(payload: Any) -> list[dict[str, Any]]:
    entities: list[dict[str, Any]] = []
    if isinstance(payload, list):
        for item in payload:
            entities.extend(_flatten(item))
    elif isinstance(payload, dict):
        graph = payload.get("@graph")
        if isinstance(graph, list):
            for item in graph:
                entities.extend(_flatten(item))
        entities.append(payload)
    return entities


def _extract_blocks(page: PageData) -> list[str]:
    soup = make_soup(page)
    blocks: list[str] = []
    for script in soup.find_all("script"):
        script_type = str(script.get("type") or "").lower().strip()
        if script_type == "application/ld+json":
            blocks.append(script.string if script.string is not None else script.get_text())
    return [block for block in blocks if block and block.strip()]


def run(crawl: CrawlResult, options: AuditOptions) -> ModuleResult:
    collector = FindingCollector("structured_data")
    notes: list[str] = []
    total = 4
    ran = 0
    html = html_pages(crawl.pages)
    if not html:
        notes.append("No HTML page could be parsed; structured data checks were not run.")
        return finalize_module("structured_data", [], checks_total=total, checks_run=0, notes=notes)

    pages_with_blocks = 0
    valid_entities: list[tuple[PageData, dict[str, Any]]] = []
    parsed_any = False

    for page in html:
        blocks = _extract_blocks(page)
        if not blocks:
            collector.add(
                "sd_jsonld_missing", "medium", "No JSON-LD structured data",
                "Structured data helps search engines and AI systems understand the business, page and offers.",
                "Add valid JSON-LD for WebSite, Organization and the most specific business type "
                "(for example ProfessionalService or LocalBusiness).",
                page.final_url, {},
                references=["https://developers.google.com/search/docs/appearance/structured-data/intro-structured-data"],
            )
            continue
        pages_with_blocks += 1
        for block in blocks:
            parsed_any = True
            try:
                payload = json.loads(block)
            except json.JSONDecodeError as exc:
                collector.add(
                    "sd_jsonld_invalid", "high", "Invalid JSON-LD block",
                    "A JSON-LD block could not be parsed, so crawlers ignore it.",
                    "Fix the JSON syntax and validate the markup with a schema validator.",
                    page.final_url, {"error": str(exc)[:160], "snippet": excerpt(block, 160)},
                )
                continue
            for entity in _flatten(payload):
                valid_entities.append((page, entity))

    # Presence check
    ran += 1 if html else 0

    # Parse check (runs whenever HTML was parsed, even if no blocks existed)
    ran += 1

    # Recommended types
    if parsed_any:
        all_types: set[str] = set()
        for _page, entity in valid_entities:
            all_types.update(_types_of(entity))
        if all_types:
            if not ({"WebSite", "Organization"} & all_types):
                collector.add(
                    "sd_recommended_types_missing", "low", "WebSite/Organization schema not declared",
                    "WebSite and Organization are the baseline entities for site identity.",
                    "Add WebSite and Organization JSON-LD with name and url.",
                    crawl.final_url, {"found_types": sorted(all_types)},
                )
            has_business = bool(all_types & RECOMMENDED_BUSINESS_TYPES) or any(
                t.endswith("LocalBusiness") or t.endswith("Service") for t in all_types
            )
            if not has_business:
                collector.add(
                    "sd_business_type_missing", "info", "No specific business schema type found",
                    "A specific type such as ProfessionalService or LocalBusiness adds business context.",
                    "Declare the most specific schema.org type that matches the business.",
                    crawl.final_url, {"found_types": sorted(all_types)},
                )
    ran += 1

    # Required fields and URL consistency
    for page, entity in valid_entities:
        types = _types_of(entity)
        for type_name in types:
            required = REQUIRED_FIELDS.get(type_name)
            if required is None and type_name.endswith("LocalBusiness"):
                required = REQUIRED_FIELDS["LocalBusiness"]
            if type_name.endswith("Service") and type_name != "Service":
                required = required or ("name",)
            if required:
                missing = [field for field in required if not entity.get(field)]
                if missing:
                    collector.add(
                        "sd_required_fields_missing", "medium", "JSON-LD entity is missing required fields",
                        "Incomplete entities give weaker or inconsistent signals to search and AI systems.",
                        "Complete the missing properties with accurate, visible business information.",
                        page.final_url, {"type": type_name, "missing_fields": missing},
                        references=["https://schema.org/" + type_name],
                    )
        entity_url = entity.get("url")
        if (
            isinstance(entity_url, str)
            and entity_url.lower().startswith(("http://", "https://"))
            and origin_of(entity_url) != origin_of(page.final_url)
        ):
            collector.add(
                "sd_url_mismatch", "low", "JSON-LD url points to another origin",
                "A structured-data URL on a different domain can split entity identity.",
                "Use the canonical URL on the audited site, or confirm cross-domain intent.",
                page.final_url, {"type": _types_of(entity), "url": entity_url},
            )
    ran += 1

    if pages_with_blocks == 0:
        notes.append("No JSON-LD blocks were found; schema type and field checks had nothing to validate.")
    return finalize_module("structured_data", collector.findings(), checks_total=total, checks_run=ran, notes=notes)
