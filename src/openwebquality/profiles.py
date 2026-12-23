"""Declared social/contact profile URLs: parsing, validation, triangulation.

Pure string logic only. This module never fetches a profile: Facebook,
Instagram, TikTok and YouTube profiles are validated for URL shape and
cross-source consistency, not read. Scraping those platforms would violate
their terms and produce false "does not exist" findings behind login walls.

Three legitimate sources are triangulated by the Social / Meta checks:

1. profiles declared by the owner (``owq.toml`` / ``--profile``),
2. visible profile links in the served HTML,
3. schema.org ``sameAs`` entries in JSON-LD.
"""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import parse_qsl, unquote, urlsplit

PLATFORMS = (
    "facebook",
    "instagram",
    "tiktok",
    "youtube",
    "whatsapp",
    "google_maps",
    "linkedin",
    "x",
)

# Platforms whose profile belongs in schema sameAs. WhatsApp is a contact
# channel, not an identity profile, so it is expected as a visible link only.
SAMEAS_PLATFORMS = frozenset(p for p in PLATFORMS if p != "whatsapp")

# Platforms where a comparable public handle exists.
HANDLE_PLATFORMS = ("facebook", "instagram", "tiktok", "youtube", "x")

_ALIASES = {
    "fb": "facebook",
    "ig": "instagram",
    "yt": "youtube",
    "wa": "whatsapp",
    "maps": "google_maps",
    "google": "google_maps",
    "gmb": "google_maps",
    "gbp": "google_maps",
    "twitter": "x",
}

_HANDLE_RE = re.compile(r"^[A-Za-z0-9._-]{1,64}$")
_PHONE_RE = re.compile(r"^\d{7,15}$")
_YOUTUBE_CHANNEL_RE = re.compile(r"^UC[A-Za-z0-9_-]{20,}$")

# First path segments that are features/content, not a business profile.
_NON_PROFILE_SEGMENTS = {
    "facebook": {
        "sharer", "sharer.php", "dialog", "login", "watch", "groups", "events",
        "marketplace", "gaming", "help", "privacy", "policies", "settings",
        "profile.php", "photo", "photos", "videos", "posts", "reel", "reels",
        "stories", "search", "hashtag", "people", "pages", "business",
    },
    "instagram": {
        "p", "reel", "reels", "stories", "explore", "accounts", "direct",
        "tv", "about", "developer", "legal", "web",
    },
    "tiktok": {"discover", "tag", "music", "video", "embed", "login", "foryou"},
    "linkedin": {"feed", "jobs", "learning", "posts", "pulse", "search", "login"},
    "x": {"home", "explore", "search", "i", "intent", "share", "hashtag", "login"},
}


@dataclass(frozen=True)
class ProfileRef:
    """One classified profile URL from one source."""

    platform: str
    url: str
    source: str  # declared | visible | sameas
    handle: str | None = None
    identity: str | None = None  # normalized comparison key within platform
    valid: bool = True
    problems: tuple[str, ...] = ()
    noncanonical: tuple[str, ...] = ()

    @property
    def key(self) -> tuple[str, str] | None:
        if not self.valid or not self.identity:
            return None
        return (self.platform, self.identity)


def normalize_platform(name: str) -> str | None:
    key = name.strip().lower().replace("-", "_").replace(" ", "_")
    key = _ALIASES.get(key, key)
    return key if key in PLATFORMS else None


def _host(url: str) -> str:
    return (urlsplit(url).hostname or "").lower()


def _segments(url: str) -> list[str]:
    return [unquote(part) for part in urlsplit(url).path.split("/") if part]


def _query(url: str) -> dict[str, str]:
    return dict(parse_qsl(urlsplit(url).query, keep_blank_values=True))


def platform_for_url(url: str) -> str | None:
    """Classify a URL by host (and path for Google Maps). No network access."""
    host = _host(url)
    if not host:
        return None
    bare = host[4:] if host.startswith("www.") else host
    if bare in ("facebook.com", "m.facebook.com", "mbasic.facebook.com", "fb.com", "fb.me"):
        return "facebook"
    if bare in ("instagram.com", "instagr.am"):
        return "instagram"
    if bare in ("tiktok.com", "vm.tiktok.com", "vt.tiktok.com"):
        return "tiktok"
    if bare in ("youtube.com", "m.youtube.com", "youtu.be", "youtube-nocookie.com"):
        return "youtube"
    if bare in ("wa.me", "api.whatsapp.com", "chat.whatsapp.com", "whatsapp.com"):
        return "whatsapp"
    if bare in ("maps.app.goo.gl", "goo.gl", "g.page", "maps.google.com"):
        return "google_maps"
    if bare.startswith("google.") or bare.endswith(".google.com"):
        if _segments(url)[:1] == ["maps"]:
            return "google_maps"
        return None
    if bare == "linkedin.com":
        return "linkedin"
    if bare in ("x.com", "twitter.com", "mobile.twitter.com"):
        return "x"
    return None


def _common_noncanonical(url: str) -> list[str]:
    notes: list[str] = []
    parts = urlsplit(url)
    if parts.scheme.lower() != "https":
        notes.append("not_https")
    host = (parts.hostname or "").lower()
    if host.startswith(("m.", "mbasic.", "mobile.")):
        notes.append("mobile_host")
    tracking = {"fbclid", "igsh", "igshid", "si", "feature", "utm_source",
                "utm_medium", "utm_campaign", "utm_term", "utm_content"}
    if tracking & {key.lower() for key in _query(url)}:
        notes.append("tracking_parameters")
    return notes


def classify_profile(url: str, source: str, platform_hint: str | None = None) -> ProfileRef | None:
    """Validate one profile URL's shape. Returns None for non-profile hosts."""
    raw = (url or "").strip()
    if not raw:
        return None
    platform = platform_for_url(raw) or platform_hint
    if platform is None:
        return None
    problems: list[str] = []
    noncanonical = _common_noncanonical(raw)
    handle: str | None = None
    identity: str | None = None
    segments = _segments(raw)
    host = _host(raw)
    bare = host[4:] if host.startswith("www.") else host

    if platform_hint and platform_for_url(raw) not in (None, platform_hint):
        problems.append("declared_platform_mismatch")

    if platform in ("facebook", "instagram", "linkedin", "x"):
        first = segments[0] if segments else ""
        if platform == "facebook" and first.lower() == "profile.php":
            problems.append("facebook_numeric_profile_url")
            profile_id = _query(raw).get("id", "")
            if profile_id.isdigit():
                identity = f"id:{profile_id}"
            else:
                problems.append("facebook_profile_id_missing")
        elif platform == "linkedin":
            if len(segments) >= 2 and segments[0].lower() in ("company", "in", "school"):
                handle = segments[1]
                identity = f"{segments[0].lower()}:{handle.lower()}"
            else:
                problems.append("linkedin_not_a_profile_url")
        elif not first or first.lower() in _NON_PROFILE_SEGMENTS.get(platform, set()):
            problems.append(f"{platform}_not_a_profile_url")
        elif not _HANDLE_RE.match(first):
            problems.append(f"{platform}_handle_invalid")
        else:
            handle = first
            identity = handle.lower()
            if len(segments) > 1:
                noncanonical.append("deep_profile_path")

    elif platform == "tiktok":
        first = segments[0] if segments else ""
        if bare in ("vm.tiktok.com", "vt.tiktok.com"):
            problems.append("tiktok_short_link_not_profile")
        elif not first.startswith("@") or not _HANDLE_RE.match(first[1:]):
            problems.append("tiktok_not_a_profile_url")
        else:
            handle = first[1:]
            identity = handle.lower()
            if len(segments) > 1:
                noncanonical.append("deep_profile_path")

    elif platform == "youtube":
        if bare == "youtu.be":
            problems.append("youtube_video_link_not_channel")
        elif segments and segments[0].startswith("@") and _HANDLE_RE.match(segments[0][1:]):
            handle = segments[0][1:]
            identity = f"handle:{handle.lower()}"
        elif len(segments) >= 2 and segments[0].lower() == "channel":
            channel_id = segments[1]
            if _YOUTUBE_CHANNEL_RE.match(channel_id):
                identity = f"channel:{channel_id}"
            else:
                problems.append("youtube_channel_id_invalid")
        elif len(segments) >= 2 and segments[0].lower() in ("c", "user"):
            handle = segments[1]
            identity = f"legacy:{handle.lower()}"
            noncanonical.append("youtube_legacy_channel_url")
        elif segments and segments[0].lower() in ("watch", "shorts", "live", "embed", "results"):
            problems.append("youtube_video_link_not_channel")
        else:
            problems.append("youtube_not_a_channel_url")

    elif platform == "whatsapp":
        phone = ""
        if bare == "wa.me":
            phone = segments[0] if segments else ""
            if phone.startswith("+"):
                noncanonical.append("whatsapp_plus_prefix")
                phone = phone[1:]
        elif bare == "api.whatsapp.com":
            phone = _query(raw).get("phone", "")
            noncanonical.append("whatsapp_api_url")
        elif bare == "chat.whatsapp.com":
            problems.append("whatsapp_group_invite_not_business_number")
        else:
            problems.append("whatsapp_not_a_chat_link")
        if phone:
            digits = re.sub(r"\D", "", phone)
            if phone != digits:
                noncanonical.append("whatsapp_phone_formatting")
            if _PHONE_RE.match(digits):
                handle = digits
                identity = digits
            else:
                problems.append("whatsapp_phone_invalid")

    elif platform == "google_maps":
        if bare in ("maps.app.goo.gl", "goo.gl", "g.page"):
            noncanonical.append("maps_short_link")
            identity = f"short:{bare}/{'/'.join(segments)}"
            if not segments:
                problems.append("maps_link_incomplete")
        elif segments[:1] == ["maps"] or bare == "maps.google.com":
            query = _query(raw)
            place = ""
            if len(segments) >= 3 and segments[1].lower() == "place":
                place = segments[2].lower()
            cid = query.get("cid") or query.get("q") or query.get("query") or ""
            identity = f"place:{place}" if place else (f"query:{cid.lower()}" if cid else "maps")
            if identity == "maps":
                noncanonical.append("maps_generic_link")
        else:
            problems.append("maps_not_a_place_link")

    valid = not problems
    return ProfileRef(
        platform=platform,
        url=raw,
        source=source,
        handle=handle,
        identity=identity if valid else identity,
        valid=valid,
        problems=tuple(problems),
        noncanonical=tuple(dict.fromkeys(noncanonical)),
    )


def parse_declared_profiles(raw: dict[str, str]) -> list[ProfileRef]:
    refs: list[ProfileRef] = []
    for name, url in sorted(raw.items()):
        platform = normalize_platform(name)
        if platform is None:
            refs.append(ProfileRef(
                platform=name.strip().lower(), url=str(url), source="declared",
                valid=False, problems=("unknown_platform",),
            ))
            continue
        ref = classify_profile(str(url), "declared", platform_hint=platform)
        if ref is None:
            ref = ProfileRef(
                platform=platform, url=str(url), source="declared",
                valid=False, problems=("unrecognized_profile_host",),
            )
        refs.append(ref)
    return refs


def load_profiles_file(path: str | Path) -> dict[str, str]:
    """Load owner-declared profiles from an owq.toml-style file.

    Accepted shapes::

        [profiles]
        facebook = "https://www.facebook.com/example"
        instagram = "https://www.instagram.com/example"

    or a flat top-level table of the same keys. Values must be strings.
    """
    file_path = Path(path)
    try:
        data = tomllib.loads(file_path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ValueError(f"Profiles file not found: {file_path}") from exc
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise ValueError(f"Profiles file is not valid TOML: {exc}") from exc
    table = data.get("profiles", data)
    if not isinstance(table, dict):
        raise ValueError("Profiles file must contain a [profiles] table of platform = URL.")
    profiles: dict[str, str] = {}
    for name, value in table.items():
        if normalize_platform(str(name)) is None:
            raise ValueError(
                f"Unknown profile platform {name!r}. Use one of: {', '.join(PLATFORMS)}."
            )
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"Profile {name!r} must be a non-empty URL string.")
        profiles[normalize_platform(str(name)) or str(name)] = value.strip()
    if not profiles:
        raise ValueError("Profiles file declares no profiles.")
    return profiles


def parse_profile_argument(value: str) -> tuple[str, str]:
    """Parse a ``--profile platform=url`` argument."""
    if "=" not in value:
        raise ValueError(f"--profile expects platform=url, got {value!r}.")
    name, url = value.split("=", 1)
    platform = normalize_platform(name)
    if platform is None:
        raise ValueError(
            f"Unknown profile platform {name!r}. Use one of: {', '.join(PLATFORMS)}."
        )
    if not url.strip():
        raise ValueError(f"--profile {name!r} needs a URL.")
    return platform, url.strip()


def identities_by_platform(refs: list[ProfileRef]) -> dict[str, set[str]]:
    result: dict[str, set[str]] = {}
    for ref in refs:
        if ref.valid and ref.identity:
            result.setdefault(ref.platform, set()).add(ref.identity)
    return result
