"""
The attributes the mixins of the analyzer share.

The analyzer was one class; it is a set of mixins now, and every mixin reads
the vocabulary, the patterns and the entry point the analyzer itself sets.
These declarations say so, so the type checker sees the whole.

The state is declared as annotations only: a class body that carries no
assignment creates no runtime attribute, so the analyzer behaves exactly as
it did. The one exception is `analyze`, which is a method stub: the context
half calls it, and the analyzer class overrides it with the real one.
"""

import re
from typing import Dict, List, Set

from .taxonomy import QueryAnalysis


class QueryAnalyzerBase:
    """The state every mixin of the analyzer reads."""

    def analyze(self, query: str) -> QueryAnalysis:
        """The entry point the analyzer class implements; the context half calls it."""
        raise NotImplementedError

    # The extraction patterns.
    PRICE_PATTERN: re.Pattern[str]
    ROOMS_PATTERN: re.Pattern[str]
    CITY_PATTERN: re.Pattern[str]
    YEAR_PATTERN: re.Pattern[str]
    ENERGY_PATTERN: re.Pattern[str]

    # The place names.
    CITY_VARIANTS: Dict[str, List[str]]

    # The intent vocabulary.
    PROPERTY_SEARCH_KEYWORDS: List[str]
    COMPARISON_KEYWORDS: List[str]
    MORTGAGE_KEYWORDS: List[str]
    MARKET_ANALYSIS_KEYWORDS: List[str]
    LOCATION_KEYWORDS: List[str]
    DOCUMENT_QA_KEYWORDS: List[str]
    RECOMMENDATION_KEYWORDS: List[str]
    URGENCY_KEYWORDS: List[str]
    VISUALIZATION_KEYWORDS: List[str]

    # The amenity vocabulary.
    PARKING_KEYWORDS: Set[str]
    GARDEN_KEYWORDS: Set[str]
    POOL_KEYWORDS: Set[str]
    FURNISHED_KEYWORDS: Set[str]
    ELEVATOR_KEYWORDS: Set[str]
