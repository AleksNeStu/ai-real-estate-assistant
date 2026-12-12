"""
Service for personalized search ranking based on user preferences.

This service provides functionality to:
- Track and aggregate user preferences from behavior
- Generate user preference profiles
- Apply personalization boosts to search results
"""

from ._log import logger
from .constants import (
    CATALOGUE_CURRENCY,
    DECLARED_LIKE_AMENITY_BOOST,
    DECLARED_LIKE_CITY_BOOST,
    DECLARED_LIKE_LISTING_BOOST,
    DECLARED_LIKE_TYPE_BOOST,
)
from .declared import DeclaredPreferences
from .profiles import PersonalizationBoost, UserPreferences
from .service import PersonalizationService, get_personalization_service
from .text import (
    _contains_sequence,
    _currency_code,
    _currency_of,
    _is_range_fragment,
    _normalise_text,
    _parse_budget,
    _place_name,
    _place_sequence,
    _scale_amount,
    _text_tokens,
    _token_sequence,
)

__all__ = [
    "CATALOGUE_CURRENCY",
    "DECLARED_LIKE_AMENITY_BOOST",
    "DECLARED_LIKE_CITY_BOOST",
    "DECLARED_LIKE_LISTING_BOOST",
    "DECLARED_LIKE_TYPE_BOOST",
    "DeclaredPreferences",
    "PersonalizationBoost",
    "PersonalizationService",
    "UserPreferences",
    "_contains_sequence",
    "_currency_code",
    "_currency_of",
    "_is_range_fragment",
    "_normalise_text",
    "_parse_budget",
    "_place_name",
    "_place_sequence",
    "_scale_amount",
    "_text_tokens",
    "_token_sequence",
    "get_personalization_service",
    "logger",
]
