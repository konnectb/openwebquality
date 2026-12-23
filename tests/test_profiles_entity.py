"""Phase 1 entity/sameAs: profile validators, config and triangulation."""

from __future__ import annotations

import pytest
from conftest import make_crawl

from openwebquality.checks import social_meta
from openwebquality.config import AuditOptions
from openwebquality.profiles import (
    classify_profile,
    load_profiles_file,
    parse_declared_profiles,
    parse_profile_argument,
)


def rule_ids(result):
    return {finding.rule_id for finding in result.findings}


def options_with(profiles):
    return AuditOptions(
        delay=0, render="off", lighthouse="off", allow_private=True,
        declared_profiles=profiles,
    )


@pytest.mark.parametrize(
    ("url", "platform", "handle"),
    [
        ("https://www.facebook.com/konnectbusa", "facebook", "konnectbusa"),
        ("https://www.instagram.com/konnectbusa/", "instagram", "konnectbusa"),
        ("https://www.tiktok.com/@konnectbusa", "tiktok", "konnectbusa"),
        ("https://www.youtube.com/@konnectbusa", "youtube", "konnectbusa"),
        ("https://wa.me/13055550142?text=Hola", "whatsapp", "13055550142"),
        ("https://www.google.com/maps/place/Konnect", "google_maps", None),
        ("https://www.linkedin.com/company/konnect", "linkedin", "konnect"),
        ("https://x.com/konnectbusa", "x", "konnectbusa"),
    ],
)
def test_classify_canonical_profiles(url, platform, handle):
    ref = classify_profile(url, "visible")
    assert ref is not None
    assert ref.platform == platform
    assert ref.handle == handle
    assert ref.valid
    assert ref.identity


@pytest.mark.parametrize(
    ("url", "problem"),
    [
        ("https://www.facebook.com/sharer/sharer.php?u=x", "facebook_not_a_profile_url"),
        ("https://www.facebook.com/profile.php?id=100088122817196",
         "facebook_numeric_profile_url"),
        ("https://www.instagram.com/p/ABC123/", "instagram_not_a_profile_url"),
        ("https://www.tiktok.com/@konnectbusa/video/123", None),  # deep path, valid
        ("https://vm.tiktok.com/ZMabc/", "tiktok_short_link_not_profile"),
        ("https://youtu.be/abc123", "youtube_video_link_not_channel"),
        ("https://www.youtube.com/watch?v=abc123", "youtube_video_link_not_channel"),
        ("https://wa.me/+1-305-555-0142", None),  # formatting notes, valid
        ("https://wa.me/123", "whatsapp_phone_invalid"),
        ("https://chat.whatsapp.com/InviteCode", "whatsapp_group_invite_not_business_number"),
    ],
)
def test_classify_rejects_non_profile_urls(url, problem):
    ref = classify_profile(url, "visible")
    assert ref is not None
    if problem is None:
        assert ref.valid
        assert ref.noncanonical
    else:
        assert not ref.valid
        assert problem in ref.problems


def test_noncanonical_notes_for_mobile_tracking_and_http():
    ref = classify_profile(
        "http://m.facebook.com/konnectbusa?fbclid=abc", "visible"
    )
    assert ref is not None and ref.valid
    assert {"not_https", "mobile_host", "tracking_parameters"} <= set(ref.noncanonical)


def test_declared_platform_mismatch_is_invalid():
    refs = parse_declared_profiles({"instagram": "https://www.facebook.com/konnectbusa"})
    assert refs[0].platform == "facebook"
    assert not refs[0].valid
    assert "declared_platform_mismatch" in refs[0].problems


def test_load_profiles_file_and_argument(tmp_path):
    path = tmp_path / "owq.toml"
    path.write_text(
        '[profiles]\nfacebook = "https://www.facebook.com/konnectbusa"\n'
        'ig = "https://www.instagram.com/konnectbusa"\n',
        encoding="utf-8",
    )
    assert load_profiles_file(path) == {
        "facebook": "https://www.facebook.com/konnectbusa",
        "instagram": "https://www.instagram.com/konnectbusa",
    }
    assert parse_profile_argument("tiktok=https://www.tiktok.com/@konnectbusa") == (
        "tiktok", "https://www.tiktok.com/@konnectbusa",
    )
    with pytest.raises(ValueError):
        parse_profile_argument("myspace=https://example.com/x")
    with pytest.raises(ValueError):
        load_profiles_file(tmp_path / "missing.toml")


def test_good_fixture_triangulates_clean_with_declared(good_html):
    profiles = {
        "facebook": "https://www.facebook.com/examplestudio",
        "instagram": "https://www.instagram.com/examplestudio",
        "tiktok": "https://www.tiktok.com/@examplestudio",
        "youtube": "https://www.youtube.com/@examplestudio",
        "whatsapp": "https://wa.me/13055550142",
        "google_maps": "https://www.google.com/maps/place/Example+Studio",
    }
    result = social_meta.run(make_crawl(good_html), options_with(profiles))
    assert result.status == "completed"
    assert result.checks_run == result.checks_total == 13
    assert result.findings == []
    assert result.score == 100


def test_mismatch_across_declared_visible_sameas(good_html):
    html = good_html.replace(
        "https://www.instagram.com/examplestudio",
        "https://www.instagram.com/otherstudio",
    )
    profiles = {"instagram": "https://www.instagram.com/examplestudio"}
    result = social_meta.run(make_crawl(html), options_with(profiles))
    assert "social_profile_mismatch" in rule_ids(result)
    finding = next(f for f in result.findings if f.rule_id == "social_profile_mismatch")
    assert finding.severity == "medium"
    evidence = finding.instances[0].evidence
    assert evidence["declared"] == ["examplestudio"]
    assert evidence["visible"] == ["otherstudio"]


def test_declared_profile_not_connected(good_html):
    profiles = {"linkedin": "https://www.linkedin.com/company/examplestudio"}
    result = social_meta.run(make_crawl(good_html), options_with(profiles))
    assert "social_profile_not_connected" in rule_ids(result)
    finding = next(
        f for f in result.findings if f.rule_id == "social_profile_not_connected"
    )
    assert finding.instances[0].evidence["missing"] == ["visible_link", "sameas"]
    # Existing site profiles are undeclared relative to this partial list.
    assert "social_profile_undeclared" in rule_ids(result)


def test_invalid_visible_profile_and_handle_inconsistency(default_options):
    html = (
        "<!doctype html><html lang='en'><head><title>Plain</title></head><body>"
        "<h1>Plain</h1>"
        "<a href='https://www.instagram.com/p/ABC/'>Post</a>"
        "<a href='https://www.facebook.com/studioone'>FB</a>"
        "<a href='https://www.tiktok.com/@studiotwo'>TikTok</a>"
        "</body></html>"
    )
    result = social_meta.run(make_crawl(html), default_options)
    ids = rule_ids(result)
    assert "social_profile_url_invalid" in ids
    assert "social_handle_inconsistent" in ids
    assert "social_entity_logo_missing" not in ids  # no business schema at all
    assert "social_favicon_missing" in ids


def test_entity_name_mismatch_ignores_legal_suffix(good_html, default_options):
    # good.html: og:site_name "Example Studio", schema "Example Studio LLC".
    result = social_meta.run(make_crawl(good_html), default_options)
    assert "social_entity_name_mismatch" not in rule_ids(result)
    renamed = good_html.replace(
        'property="og:site_name" content="Example Studio"',
        'property="og:site_name" content="Different Brand"',
    )
    result = social_meta.run(make_crawl(renamed), default_options)
    assert "social_entity_name_mismatch" in rule_ids(result)
