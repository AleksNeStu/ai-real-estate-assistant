"""The preferences the buyer DECLARED, parsed out of the free text of their memory."""

from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any, Optional

from core.security_utils import sanitize_for_log

from ._log import logger
from .constants import (
    CATALOGUE_CURRENCY,
    DECLARED_LIKE_AMENITY_BOOST,
    DECLARED_LIKE_CITY_BOOST,
    DECLARED_LIKE_TYPE_BOOST,
)
from .text import (
    _contains_sequence,
    _currency_of,
    _parse_budget,
    _place_name,
    _place_sequence,
    _text_tokens,
    _token_sequence,
)


@dataclass
class DeclaredPreferences:
    """
    What the buyer SAID, parsed out of the free text of their memory.

    The behavioural profile says what the buyer clicked; these facts say what
    the buyer asked for. They are kept apart because they behave differently:
    a declared budget narrows the price range, a declared ruled-out area
    removes the area outright, and a declared liked feature adds weight.
    """

    # The price the buyer stated. Either bound may be None.
    price_min: Optional[float] = None
    price_max: Optional[float] = None

    # The currency the buyer stated the budget in. None means the
    # catalogue's own currency.
    price_currency: Optional[str] = None

    # The token sequences of the areas the buyer ruled out, in the order the
    # buyer wrote them.
    ruled_out_areas: list[tuple[str, ...]] = field(default_factory=list)

    # The token sets of the features the buyer liked - a liked fact that
    # names a FEATURE, not a listing.
    liked_features: list[frozenset[str]] = field(default_factory=list)

    # The ids of the listings the buyer liked. A like that names a listing
    # weighs that listing and not every flat of its kind.
    liked_listing_ids: set[str] = field(default_factory=set)

    # The ids of the listings the buyer disliked. A dislike removes the
    # listing outright, like a ruled-out area removes an area.
    disliked_listing_ids: set[str] = field(default_factory=set)

    @property
    def is_active(self) -> bool:
        """True when the buyer declared anything at all."""
        return bool(
            self.price_min is not None
            or self.price_max is not None
            or self.ruled_out_areas
            or self.liked_features
            or self.liked_listing_ids
            or self.disliked_listing_ids
        )

    @classmethod
    def from_facts(cls, facts: Iterable[Any]) -> "DeclaredPreferences":
        """
        Build the declared preferences out of the buyer's memory facts.

        A fact that cannot be parsed is ignored - it never makes the whole
        memory unreadable.

        Args:
            facts: The buyer's facts. Anything with ``kind`` and ``content``.

        Returns:
            The parsed DeclaredPreferences.
        """
        declared = cls()

        for fact in facts or []:
            kind = getattr(fact, "kind", "")
            content = getattr(fact, "content", "") or ""
            listing_id = str(getattr(fact, "listing_id", "") or "")

            if kind == "budget":
                currency = _currency_of(content)
                if currency and currency != CATALOGUE_CURRENCY:
                    # The catalogue is priced in PLN. A budget in another
                    # currency cannot be compared with its prices, and there
                    # is no rate here - so the fact is ignored, not converted
                    # by a guess.
                    logger.info(
                        "Buyer memory: a budget in %s is ignored, the catalogue is in %s",
                        currency,
                        CATALOGUE_CURRENCY,
                    )
                    continue
                minimum, maximum = _parse_budget(content)
                if minimum is not None:
                    declared.price_min = (
                        minimum if declared.price_min is None else max(declared.price_min, minimum)
                    )
                if maximum is not None:
                    declared.price_max = (
                        maximum if declared.price_max is None else min(declared.price_max, maximum)
                    )
                if declared.price_min is not None or declared.price_max is not None:
                    declared.price_currency = currency or CATALOGUE_CURRENCY
            elif kind == "ruled_out_area":
                tokens = _place_sequence(content)
                if tokens:
                    declared.ruled_out_areas.append(tokens)
            elif kind == "liked":
                if listing_id:
                    # A like that names a listing weighs that listing and
                    # not every flat of its kind.
                    declared.liked_listing_ids.add(listing_id)
                else:
                    feature_tokens = _text_tokens(content)
                    if feature_tokens:
                        declared.liked_features.append(frozenset(feature_tokens))
            elif kind == "disliked":
                if listing_id:
                    # A dislike removes the listing outright.
                    declared.disliked_listing_ids.add(listing_id)
                else:
                    logger.info(
                        "Buyer memory: a disliked fact without a listing is ignored: %s",
                        sanitize_for_log(content),
                    )

        return declared

    def excludes_property(self, property_data: dict[str, Any]) -> bool:
        """
        Tell whether the buyer does not want to see this property.

        A ruled-out area is a FILTER, not a weight: it removes the area
        outright, where a weight could be outvoted by other signals. A
        listing the buyer DISLIKED is the same kind of signal, and it names
        the listing itself.

        The place the buyer named must appear in the property's place as a
        CONTIGUOUS run of words, not as a bag of words: "Nowe Miasto" does
        not rule out the district "Miasto", it rules out "Nowe Miasto".
        """
        if self.disliked_listing_ids:
            listing_id = str(property_data.get("id", "") or "")
            if listing_id and listing_id in self.disliked_listing_ids:
                return True

        if not self.ruled_out_areas:
            return False

        for key in ("city", "district", "region", "area", "neighborhood"):
            place = _place_name(property_data.get(key))
            if not place:
                continue
            tokens = _token_sequence(place)
            if tokens and any(_contains_sequence(tokens, area) for area in self.ruled_out_areas):
                return True
        return False

    def is_liked_listing(self, property_data: dict[str, Any]) -> bool:
        """Whether this property is the listing the buyer said they liked."""
        if not self.liked_listing_ids:
            return False
        listing_id = str(property_data.get("id", "") or "")
        return bool(listing_id) and listing_id in self.liked_listing_ids

    def liked_boost(self, property_data: dict[str, Any]) -> tuple[float, float, float]:
        """
        The weight a declared like adds - like a favourite does.

        Returns:
            (city_boost, type_boost, amenity_boost).
        """
        if not self.liked_features:
            return 0.0, 0.0, 0.0

        city_boost = 0.0
        type_boost = 0.0
        amenity_boost = 0.0

        place = _place_name(property_data.get("city"))
        if place:
            tokens = _text_tokens(place)
            if tokens and any(tokens <= like for like in self.liked_features):
                city_boost = DECLARED_LIKE_CITY_BOOST

        property_type = property_data.get("property_type")
        if property_type:
            tokens = _text_tokens(str(property_type))
            if tokens and any(tokens <= like for like in self.liked_features):
                type_boost = DECLARED_LIKE_TYPE_BOOST

        amenities = property_data.get("amenities") or []
        if isinstance(amenities, (list, tuple, set)):
            for amenity in amenities:
                tokens = _text_tokens(str(amenity))
                if tokens and any(tokens <= like for like in self.liked_features):
                    amenity_boost += DECLARED_LIKE_AMENITY_BOOST
        amenity_boost = min(0.3, amenity_boost)

        return city_boost, type_boost, amenity_boost
