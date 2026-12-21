"""Basic security configuration checks (headers, HTTPS, mixed content, cookies).

This is a configuration review, not a penetration test. Only the main page
response and its HTML are inspected.
"""

from __future__ import annotations

from urllib.parse import urlsplit

from ..config import AuditOptions
from ..crawler import CrawlResult
from ..models import ModuleResult
from ..scoring import finalize_module
from .common import FindingCollector, html_pages, make_soup


def run(crawl: CrawlResult, options: AuditOptions) -> ModuleResult:
    collector = FindingCollector("security")
    notes = [
        "Scope: basic configuration review of the main page only. "
        "This is not a vulnerability scan or penetration test."
    ]
    main = crawl.main_page
    total = 9
    ran = 0
    final_url = main.final_url
    is_https = urlsplit(final_url).scheme == "https"

    # 1. HTTPS
    total += 0
    ran_https = True
    if not is_https:
        collector.add(
            "sec_https_missing", "high", "Site is not served over HTTPS",
            "Traffic sent over plain HTTP can be read or modified in transit.",
            "Serve all pages over HTTPS and redirect HTTP requests to HTTPS.",
            final_url, {"scheme": urlsplit(final_url).scheme},
        )
    ran += 1 if ran_https else 0

    # 2. HSTS
    ran += 1
    hsts = main.header("strict-transport-security")
    if is_https and not hsts:
        collector.add(
            "sec_hsts_missing", "medium", "Missing HSTS header",
            "Strict-Transport-Security tells browsers to always use HTTPS for this host.",
            "Add Strict-Transport-Security with a long max-age once HTTPS is stable on all subdomains.",
            final_url, {},
        )

    # 3. CSP
    ran += 1
    csp = main.header("content-security-policy")
    if not csp:
        collector.add(
            "sec_csp_missing", "medium", "Missing Content-Security-Policy",
            "CSP reduces the impact of script injection and unwanted third-party resources.",
            "Define a Content-Security-Policy that allows only the sources you need.",
            final_url, {},
        )
    elif "unsafe-inline" in csp.lower() or "unsafe-eval" in csp.lower():
        collector.add(
            "sec_csp_weak", "low", "CSP allows unsafe-inline or unsafe-eval",
            "Allowing inline script or eval weakens the protection CSP provides.",
            "Replace inline scripts with nonce- or hash-based allowances and remove unsafe-eval.",
            final_url, {"contains_unsafe_inline": "unsafe-inline" in csp.lower(),
                        "contains_unsafe_eval": "unsafe-eval" in csp.lower()},
        )

    # 4. X-Content-Type-Options
    ran += 1
    xcto = (main.header("x-content-type-options") or "").lower()
    if xcto != "nosniff":
        collector.add(
            "sec_x_content_type_options_missing", "low", "Missing X-Content-Type-Options: nosniff",
            "Without nosniff, browsers may guess content types and run files unexpectedly.",
            "Add the header X-Content-Type-Options: nosniff to all responses.",
            final_url, {"value": xcto or None},
        )

    # 5. Referrer-Policy
    ran += 1
    if not main.header("referrer-policy"):
        collector.add(
            "sec_referrer_policy_missing", "low", "Missing Referrer-Policy header",
            "A referrer policy limits how much URL data is sent to other sites.",
            "Add Referrer-Policy: strict-origin-when-cross-origin or a stricter policy.",
            final_url, {},
        )

    # 6. Permissions-Policy
    ran += 1
    if not main.header("permissions-policy"):
        collector.add(
            "sec_permissions_policy_missing", "info", "Missing Permissions-Policy header (recommended)",
            "Permissions-Policy restricts access to browser features such as camera, microphone and geolocation.",
            "Add a Permissions-Policy that disables features the site does not use.",
            final_url, {},
        )

    # 7. Frame protection
    ran += 1
    xfo = (main.header("x-frame-options") or "").lower()
    csp_lower = (csp or "").lower()
    if not xfo and "frame-ancestors" not in csp_lower:
        collector.add(
            "sec_frame_protection_missing", "low", "No clickjacking protection",
            "The page can be framed by other sites, which enables clickjacking.",
            "Add CSP frame-ancestors 'none' (preferred) or X-Frame-Options: DENY.",
            final_url, {},
        )

    # 8. Mixed content (passive/active subresources on HTTPS pages)
    ran += 1
    if is_https and html_pages([main]):
        soup = make_soup(main)
        active: list[str] = []
        passive: list[str] = []
        for script in soup.find_all("script", src=True):
            if str(script["src"]).lower().startswith("http://"):
                active.append(str(script["src"]))
        for frame in soup.find_all("iframe", src=True):
            if str(frame["src"]).lower().startswith("http://"):
                active.append(str(frame["src"]))
        for link in soup.find_all("link", href=True):
            rels = [str(rel).lower() for rel in (link.get("rel") or [])]
            if "stylesheet" in rels and str(link["href"]).lower().startswith("http://"):
                active.append(str(link["href"]))
        for tag_name, attr in (("img", "src"), ("source", "src"), ("video", "poster")):
            for tag in soup.find_all(tag_name):
                value = str(tag.get(attr) or "")
                if value.lower().startswith("http://"):
                    passive.append(value)
        if active:
            collector.add(
                "sec_mixed_active_content", "high", "Active mixed content on HTTPS page",
                "Scripts, stylesheets or frames loaded over HTTP can be blocked or tampered with.",
                "Load all active subresources over HTTPS.",
                final_url, count=len(active),
                instances=[{"url": final_url, "evidence": {"resource": item[:200]}} for item in active[:6]],
            )
        if passive:
            collector.add(
                "sec_mixed_passive_content", "low", "Passive mixed content on HTTPS page",
                "Images or media loaded over HTTP trigger browser warnings and weaken trust.",
                "Load images and media over HTTPS.",
                final_url, count=len(passive),
                instances=[{"url": final_url, "evidence": {"resource": item[:200]}} for item in passive[:6]],
            )

    # 9. Cookie flags
    ran += 1
    for raw_cookie in main.header_all("set-cookie"):
        parts = [part.strip() for part in raw_cookie.split(";")]
        if not parts or not parts[0]:
            continue
        name = parts[0].split("=", 1)[0].strip() or "(unnamed)"
        attrs = {part.split("=", 1)[0].strip().lower() for part in parts[1:] if part}
        if "secure" not in attrs:
            collector.add(
                "sec_cookie_missing_secure", "medium", "Cookie without Secure flag",
                "A cookie without the Secure flag can be sent over plain HTTP.",
                "Add the Secure attribute to every cookie served over HTTPS.",
                final_url, {"cookie": name},
            )
        if "samesite" not in attrs:
            collector.add(
                "sec_cookie_samesite_missing", "low", "Cookie without SameSite attribute",
                "SameSite limits cross-site cookie sending and reduces CSRF exposure.",
                "Add SameSite=Lax or SameSite=Strict unless cross-site use is required.",
                final_url, {"cookie": name},
            )
        sensitive = any(token in name.lower() for token in ("sess", "token", "auth", "jwt", "sid"))
        if sensitive and "httponly" not in attrs:
            collector.add(
                "sec_cookie_missing_httponly", "low", "Sensitive-looking cookie without HttpOnly",
                "Cookies that look session-related should not be readable by JavaScript.",
                "Add the HttpOnly attribute to session and authentication cookies.",
                final_url, {"cookie": name},
            )

    if total != 9:
        # Defensive guard if check count changes.
        total = 9
    return finalize_module("security", collector.findings(), checks_total=total, checks_run=ran, notes=notes)
