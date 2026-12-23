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


def _parse_csp(csp: str) -> dict[str, set[str]]:
    """Parse a CSP header into {directive: {source tokens}}.

    Directive names and keyword tokens are case-insensitive and keywords are
    normally quoted (``'unsafe-inline'``), so tokens are lowercased and
    unquoted for exact matching. Exact token matching avoids flagging a host
    such as ``https://unsafe-inline.example.com``. Per the CSP spec, the
    first occurrence of a duplicated directive wins.
    """
    directives: dict[str, set[str]] = {}
    for part in csp.split(";"):
        tokens = part.split()
        if not tokens:
            continue
        name = tokens[0].lower()
        if name in directives:
            continue
        directives[name] = {token.strip("'\"").lower() for token in tokens[1:]}
    return directives


def _effective_directive(
    directives: dict[str, set[str]], *names: str
) -> tuple[str, set[str]] | None:
    """Return the first present directive in a CSP fallback chain."""
    for name in names:
        if name in directives:
            return name, directives[name]
    return None


def _csp_unsafe_directives(csp: str) -> dict[str, list[str]]:
    """Locate effective unsafe script/style allowances, honoring fallbacks.

    ``script-src-elem``/``script-src-attr`` fall back to ``script-src`` and
    then ``default-src`` (likewise for styles), so ``'unsafe-inline'`` in
    ``default-src`` is not a script weakness when ``script-src`` overrides
    it, but is a style weakness when no style directive overrides it.
    ``'unsafe-eval'`` only governs script execution, and ``'unsafe-inline'``
    in unrelated directives (e.g. ``img-src``) has no effect, so neither is
    reported.
    """
    directives = _parse_csp(csp)
    script_inline: list[str] = []
    for chain in (
        ("script-src-elem", "script-src", "default-src"),
        ("script-src-attr", "script-src", "default-src"),
    ):
        effective = _effective_directive(directives, *chain)
        if effective and "unsafe-inline" in effective[1] and effective[0] not in script_inline:
            script_inline.append(effective[0])
    script_eval: list[str] = []
    effective_script = _effective_directive(directives, "script-src", "default-src")
    if effective_script and "unsafe-eval" in effective_script[1]:
        script_eval.append(effective_script[0])
    style_inline: list[str] = []
    for chain in (
        ("style-src-elem", "style-src", "default-src"),
        ("style-src-attr", "style-src", "default-src"),
    ):
        effective = _effective_directive(directives, *chain)
        if effective and "unsafe-inline" in effective[1] and effective[0] not in style_inline:
            style_inline.append(effective[0])
    return {
        "script_unsafe_inline_directives": script_inline,
        "script_unsafe_eval_directives": script_eval,
        "style_unsafe_inline_directives": style_inline,
    }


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
    else:
        unsafe = _csp_unsafe_directives(csp)
        script_weak = bool(
            unsafe["script_unsafe_inline_directives"] or unsafe["script_unsafe_eval_directives"]
        )
        style_weak = bool(unsafe["style_unsafe_inline_directives"])
        evidence = {
            "contains_unsafe_inline": bool(
                unsafe["script_unsafe_inline_directives"]
                or unsafe["style_unsafe_inline_directives"]
            ),
            "contains_unsafe_eval": bool(unsafe["script_unsafe_eval_directives"]),
            **unsafe,
        }
        if script_weak:
            # Inline script / eval is the injection-relevant weakness: low
            # (4-point penalty), as before this directive-aware parsing.
            collector.add(
                "sec_csp_weak", "low", "CSP allows unsafe-inline or unsafe-eval for scripts",
                "Allowing inline script or eval weakens the protection CSP provides "
                "against script injection.",
                "Replace inline scripts with nonce- or hash-based allowances "
                "(ideally with 'strict-dynamic') and remove unsafe-eval.",
                final_url, evidence,
            )
        elif style_weak:
            # Style-only 'unsafe-inline' (common with CSS-in-JS/animation
            # libraries) does not enable script execution, so it is reported
            # for visibility as info, which never reduces the score.
            collector.add(
                "sec_csp_weak", "info", "CSP allows unsafe-inline for styles only",
                "Inline styles are allowed, but scripts are not weakened by this: "
                "style-src 'unsafe-inline' does not enable script execution. "
                "It is reported for visibility and does not reduce the score.",
                "If practical, move inline styles to stylesheets or nonce/hash-based "
                "style allowances; keep script-src free of unsafe-inline/unsafe-eval.",
                final_url, evidence,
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
