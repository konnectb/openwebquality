"""robots.txt parser tests."""

from __future__ import annotations

from openwebquality.robots import parse_robots


def test_groups_are_merged_for_same_agent_and_wildcard_fallback() -> None:
    rules = parse_robots(
        """
        # comment
        User-agent: *
        Disallow: /private/
        Allow: /private/public

        User-agent: GPTBot
        Disallow: /private/
        Allow: /private/public

        Sitemap: https://example.com/sitemap.xml
        """
    )
    assert rules.is_allowed("SomeBot/1.0", "/") is True
    assert rules.is_allowed("SomeBot/1.0", "/private/x") is False
    assert rules.is_allowed("SomeBot/1.0", "/private/public/page") is True
    assert rules.sitemaps == ["https://example.com/sitemap.xml"]


def test_specific_bot_group_overrides_wildcard() -> None:
    rules = parse_robots(
        """
        User-agent: *
        Allow: /

        User-agent: GPTBot
        Disallow: /

        User-agent: OAI-SearchBot
        Allow: /
        """
    )
    assert rules.is_allowed("GPTBot/1.2", "/") is False
    assert rules.is_allowed("OAI-SearchBot/1.0", "/pricing") is True
    assert rules.is_allowed("PerplexityBot/1.0", "/pricing") is True
    assert rules.is_allowed("Mozilla/5.0 (compatible; GPTBot/1.2)", "/") is False


def test_longest_match_wins_and_allow_wins_ties() -> None:
    rules = parse_robots(
        """
        User-agent: *
        Disallow: /docs
        Allow: /docs
        Disallow: /docs/secret
        """
    )
    assert rules.is_allowed("bot", "/docs") is True
    assert rules.is_allowed("bot", "/docs/secret") is False


def test_wildcards_and_end_anchor() -> None:
    rules = parse_robots(
        """
        User-agent: *
        Disallow: /*.pdf$
        Disallow: /search?*q=
        Allow: /files/public.pdf
        """
    )
    assert rules.is_allowed("bot", "/manual.pdf") is False
    assert rules.is_allowed("bot", "/search?q=test") is False
    assert rules.is_allowed("bot", "/files/public.pdf") is True
    assert rules.is_allowed("bot", "/manual.pdf?v=2") is True


def test_empty_disallow_allows_everything() -> None:
    rules = parse_robots("User-agent: *\nDisallow:\n")
    assert rules.is_allowed("bot", "/anything") is True


def test_missing_rules_allows_by_default() -> None:
    rules = parse_robots("")
    assert rules.is_allowed("bot", "/") is True
    assert rules.rules_for("bot") == ([], None)
