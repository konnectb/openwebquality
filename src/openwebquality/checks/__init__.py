"""Check modules for OpenWebQuality."""

from . import (
    accessibility,
    ai_readiness,
    performance,
    security,
    social_meta,
    structured_data,
    technical_seo,
)

MODULE_RUNNERS = (
    technical_seo,
    ai_readiness,
    structured_data,
    social_meta,
    accessibility,
    performance,
    security,
)

__all__ = ["MODULE_RUNNERS"]
