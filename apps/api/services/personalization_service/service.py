"""The service that personalizes the ranking of search results."""

from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.security_utils import sanitize_for_log
from db.models import UserPreferenceProfile
from services.buyer_memory_service import BuyerMemoryService

from ._log import logger
from .constants import DECLARED_LIKE_LISTING_BOOST
from .declared import DeclaredPreferences
from .profiles import PersonalizationBoost, UserPreferences
from .text import _currency_code


class PersonalizationService:
    """Service for personalized search ranking."""

    # Weight for favorites vs views in preference aggregation
    FAVORITE_WEIGHT = 2.0
    VIEW_WEIGHT = 1.0

    # Minimum interactions before personalization activates
    MIN_INTERACTIONS = 3

    def __init__(self, session: AsyncSession, memory_service: Optional[BuyerMemoryService] = None):
        self.session = session
        # The buyer's memory is the source of the DECLARED facts. It is a
        # dependency, not a global, so the service stays testable and the
        # memory is read through the one service that owns the table.
        self.memory_service = memory_service or BuyerMemoryService(session)

    async def get_user_preferences(self, user_id: str) -> Optional[UserPreferences]:
        """
        Get the preference profile for a user.

        Args:
            user_id: The user ID.

        Returns:
            UserPreferences or None if not found.
        """
        result = await self.session.execute(
            select(UserPreferenceProfile).where(UserPreferenceProfile.user_id == user_id)
        )
        profile = result.scalar_one_or_none()

        if profile:
            return UserPreferences.from_model(profile)
        return None

    async def get_or_create_preferences(self, user_id: str) -> UserPreferences:
        """
        Get or create a preference profile for a user.

        Args:
            user_id: The user ID.

        Returns:
            UserPreferences (creates new if not exists).
        """
        prefs = await self.get_user_preferences(user_id)

        if prefs:
            return prefs

        # Create new profile
        profile = UserPreferenceProfile(user_id=user_id)
        self.session.add(profile)
        await self.session.commit()
        await self.session.refresh(profile)

        return UserPreferences.from_model(profile)

    async def get_declared_preferences(self, user_id: str) -> DeclaredPreferences:
        """
        Get the facts the buyer DECLARED - their budget, the areas they ruled
        out and the features they liked.

        The behavioural profile says what the buyer clicked; this says what the
        buyer asked for. A memory that cannot be read is treated as no memory:
        the ranking then falls back to the behavioural profile.

        Args:
            user_id: The user ID.

        Returns:
            The parsed DeclaredPreferences - empty when the buyer said nothing.
        """
        try:
            facts = await self.memory_service.recall_for_user(user_id, limit=50)
        except Exception:  # noqa: BLE001 - the memory must never break ranking
            logger.warning(
                "Buyer memory unavailable for %s, falling back to behaviour",
                sanitize_for_log(user_id),
            )
            return DeclaredPreferences()

        return DeclaredPreferences.from_facts(facts)

    async def update_preferences_from_interaction(
        self,
        user_id: str,
        property_data: dict[str, Any],
        interaction_type: str,
    ) -> UserPreferences:
        """
        Update user preferences based on a property interaction.

        Args:
            user_id: The user ID.
            property_data: Property metadata (city, price, rooms, etc.).
            interaction_type: Type of interaction ("view", "favorite", "contact").

        Returns:
            Updated UserPreferences.
        """
        prefs = await self.get_or_create_preferences(user_id)

        # Get current profile
        result = await self.session.execute(
            select(UserPreferenceProfile).where(UserPreferenceProfile.user_id == user_id)
        )
        profile = result.scalar_one_or_none()

        if not profile:
            return prefs

        # Determine weight based on interaction type
        weight = self.VIEW_WEIGHT
        if interaction_type == "favorite":
            weight = self.FAVORITE_WEIGHT
            profile.favorite_count += 1
        elif interaction_type == "contact":
            weight = self.FAVORITE_WEIGHT * 1.5  # Contact is strongest signal
        else:
            profile.view_count += 1

        # Update city preference
        city = property_data.get("city")
        if city:
            cities = [dict(item) for item in (profile.preferred_cities or [])]
            for item in cities:
                if item.get("city") == city:
                    current_weight = float(item.get("weight", 0.0))
                    item["weight"] = min(1.0, current_weight + weight * 0.1)  # Cap at 1.0
                    break
            else:
                cities.append({"city": city, "weight": min(1.0, weight * 0.1)})
            profile.preferred_cities = cities

        # Update price range
        price = property_data.get("price")
        if price:
            price_float = float(price)
            if profile.preferred_price_min is None:
                profile.preferred_price_min = price_float
            else:
                # Slowly adjust range
                profile.preferred_price_min = profile.preferred_price_min * 0.9 + price_float * 0.1
            if profile.preferred_price_max is None:
                profile.preferred_price_max = price_float
            else:
                profile.preferred_price_max = profile.preferred_price_max * 0.9 + price_float * 0.1

        # Update rooms preference
        rooms = property_data.get("rooms")
        if rooms is not None:
            rooms_int = int(rooms)
            preferred_rooms = profile.preferred_rooms or []
            if rooms_int not in preferred_rooms:
                preferred_rooms.append(rooms_int)
            profile.preferred_rooms = preferred_rooms

        # Update property type preference
        property_type = property_data.get("property_type")
        if property_type:
            preferred_types = profile.preferred_property_types or []
            if property_type not in preferred_types:
                preferred_types.append(property_type)
            profile.preferred_property_types = preferred_types

        # Update amenity weights
        amenities = property_data.get("amenities", [])
        if amenities:
            amenity_weights = profile.amenity_weights or {}
            for amenity in amenities:
                current = amenity_weights.get(amenity, 0.0)
                amenity_weights[amenity] = min(1.0, current + weight * 0.1)
            profile.amenity_weights = amenity_weights

        await self.session.commit()
        await self.session.refresh(profile)

        return UserPreferences.from_model(profile)

    def calculate_personalization_boost(
        self,
        property_data: dict[str, Any],
        preferences: UserPreferences,
        personalization_weight: float = 0.2,
        declared: Optional[DeclaredPreferences] = None,
    ) -> PersonalizationBoost:
        """
        Calculate personalization boost for a property.

        The behavioural profile and the DECLARED facts are learned side by
        side. The declared facts arrive as an optional argument rather than
        through UserPreferences, because they come from the buyer's memory -
        an async read - while this method is synchronous and its existing
        callers pass the behavioural profile alone. With no declared facts the
        result is exactly what it was before.

        Args:
            property_data: Property metadata.
            preferences: User preferences (the behavioural profile).
            personalization_weight: Overall weight for personalization (0-0.5).
            declared: The facts the buyer declared. Optional.

        Returns:
            PersonalizationBoost with boost components.
        """
        property_id = str(property_data.get("id", ""))

        boost = PersonalizationBoost(
            property_id=property_id,
            total_boost=0.0,
        )

        if declared is None:
            declared = DeclaredPreferences()

        # Check if we have enough data for personalization. A buyer who SAID
        # what they want does not need a click history for that to count.
        total_interactions = preferences.view_count + preferences.favorite_count
        if total_interactions < self.MIN_INTERACTIONS and not declared.is_active:
            return boost

        # City boost
        city = property_data.get("city", "")
        if city and city in preferences.preferred_cities:
            boost.city_boost = preferences.preferred_cities[city] * 0.3

        # Price range boost. A stated budget is the buyer's own words: it
        # wins outright. It is never diluted by the behavioural range, and it
        # never collapses into an empty range - a buyer who says "up to 500k"
        # gets that ceiling enforced, whatever they clicked before.
        price = property_data.get("price")
        price_float = self._as_float(price)
        behavioural_min = preferences.preferred_price_min or None
        behavioural_max = preferences.preferred_price_max or None

        declared_min = declared.price_min
        declared_max = declared.price_max

        # A budget in another currency than the property's price cannot be
        # compared with it. The catalogue is priced in one currency, so this
        # only bites in a mixed catalogue - and then the stated budget does
        # not apply to that property at all. A row that states NO currency
        # keeps the budget: a gap in the catalogue's data is not a reason to
        # drop what the buyer said.
        property_currency = _currency_code(property_data.get("currency"))
        if (
            (declared_min is not None or declared_max is not None)
            and declared.price_currency
            and property_currency
        ):
            if declared.price_currency != property_currency:
                declared_min = declared_max = None

        if declared_min is None and declared_max is None:
            # Nothing was stated - the behavioural range is all there is.
            price_min, price_max = behavioural_min, behavioural_max
            strict_min = strict_max = False
        else:
            # At least one bound was stated. The stated floor and the stated
            # ceiling are read once, narrowed, and the behavioural bounds
            # fill in only where the buyer said nothing.
            stated_min = declared_min
            stated_max = declared_max
            strict_min = stated_min is not None
            strict_max = stated_max is not None
            price_max = stated_max
            if price_max is None and behavioural_max is not None and stated_min is not None:
                # The behavioural ceiling only survives when it does not
                # contradict the stated floor.
                price_max = behavioural_max if behavioural_max >= stated_min else None
            price_min = stated_min
            if price_min is None and behavioural_min is not None and stated_max is not None:
                # The behavioural floor only survives when it does not
                # contradict the stated ceiling.
                price_min = behavioural_min if behavioural_min <= stated_max else None
            if price_min is not None and price_max is not None and price_min > price_max:
                # A contradictory pair of stated bounds: keep the ceiling,
                # which is the one the buyer refuses to cross.
                price_min = None

        if price and price_float is not None and (price_min is not None or price_max is not None):
            if price_min is not None and price_max is not None:
                if price_min <= price_float <= price_max:
                    boost.price_boost = 0.2
                else:
                    # Penalize if too far outside range
                    range_center = (price_min + price_max) / 2
                    range_size = (price_max - price_min) / 2
                    if range_size > 0:
                        deviation = abs(price_float - range_center) / range_size
                        boost.price_boost = max(-0.3, 0.2 - deviation * 0.2)
                    elif strict_min or strict_max:
                        # A stated single price: anything else is out.
                        deviation = abs(price_float - price_min) / max(price_min, 1.0)
                        boost.price_boost = max(-0.3, -0.3 * deviation)
            elif price_max is not None:
                # A one-sided ceiling ("up to 500k") still tells us where the
                # ceiling is.
                if price_float > price_max:
                    deviation = (price_float - price_max) / max(price_max, 1.0)
                    if strict_max:
                        # A stated ceiling is enforced: above it the boost is
                        # negative, not merely smaller.
                        boost.price_boost = max(-0.3, -0.3 * deviation)
                    else:
                        boost.price_boost = max(-0.3, 0.2 - deviation * 0.2)
                else:
                    boost.price_boost = 0.2
            elif price_min is not None:
                if price_float < price_min:
                    deviation = (price_min - price_float) / max(price_min, 1.0)
                    if strict_min:
                        boost.price_boost = max(-0.3, -0.3 * deviation)
                    else:
                        boost.price_boost = max(-0.3, 0.2 - deviation * 0.2)
                else:
                    boost.price_boost = 0.2

        # Rooms boost
        rooms = property_data.get("rooms")
        if rooms is not None and int(rooms) in preferences.preferred_rooms:
            boost.rooms_boost = 0.15

        # Property type boost
        property_type = property_data.get("property_type")
        if property_type and property_type in preferences.preferred_property_types:
            boost.type_boost = 0.2

        # Amenity boost
        amenities = property_data.get("amenities", [])
        if amenities and preferences.amenity_weights:
            amenity_match = sum(preferences.amenity_weights.get(a, 0.0) for a in amenities)
            boost.amenity_boost = min(0.3, amenity_match * 0.1)

        # A declared like weighs like a favourite: it adds weight, it never
        # removes anything. A like that names a LISTING weighs that listing
        # - not every flat of its kind.
        like_city, like_type, like_amenity = declared.liked_boost(property_data)
        boost.city_boost += like_city
        boost.type_boost += like_type
        boost.amenity_boost = min(0.3, boost.amenity_boost + like_amenity)
        boost.declared_boost = like_city + like_type + like_amenity
        if declared.is_liked_listing(property_data):
            boost.listing_boost = DECLARED_LIKE_LISTING_BOOST

        # Calculate total boost with weight
        raw_boost = (
            boost.city_boost
            + boost.price_boost
            + boost.rooms_boost
            + boost.type_boost
            + boost.amenity_boost
            + boost.listing_boost
        )

        # Apply personalization weight
        boost.total_boost = raw_boost * personalization_weight

        return boost

    @staticmethod
    def _as_float(value: Any) -> Optional[float]:
        """Read a number out of a property field, or None when it is not one."""
        if value is None or value == "":
            return None
        try:
            return float(value)
        except (TypeError, ValueError):
            return None

    async def calculate_preference_embedding(
        self,
        user_id: str,
        property_embeddings: dict[str, bytes],
    ) -> Optional[bytes]:
        """
        Calculate user preference embedding from property embeddings.

        The preference embedding is a weighted average of property embeddings
        from viewed and favorited properties.

        Args:
            user_id: The user ID.
            property_embeddings: Dict mapping property_id to embedding bytes.

        Returns:
            Preference embedding as bytes, or None if not enough data.
        """
        # This would need to join with interaction data to get viewed/favorited
        # properties. For now, we'll leave this as a placeholder.
        # In a full implementation, this would:
        # 1. Get all viewed/favorited property IDs for the user
        # 2. Get their embeddings
        # 3. Compute weighted average (favorites weighted more)
        # 4. Store the result

        logger.debug(
            "Preference embedding calculation not implemented for %s", sanitize_for_log(user_id)
        )
        return None

    async def apply_personalization_to_results(
        self,
        results: list[tuple[Any, float]],
        user_id: str,
        personalization_weight: float = 0.2,
        keep_order: bool = False,
    ) -> list[tuple[Any, float]]:
        """
        Apply personalization boosts to search results.

        Args:
            results: List of (document, score) tuples.
            user_id: The user ID.
            personalization_weight: Weight for personalization (0-0.5).
            keep_order: Keep the order the caller brought. A buyer who asked
                for "cheapest first" gets the cheapest first - the buyer's
                own rules still remove what they ruled out, but they do not
                overrule the sort they asked for.

        Returns:
            Re-ranked results with personalization applied. A result in an
            area the buyer ruled out is not in the returned list at all.
        """
        preferences = await self.get_user_preferences(user_id)
        declared = await self.get_declared_preferences(user_id)

        if not preferences and not declared.is_active:
            return results

        if preferences is None:
            preferences = UserPreferences(user_id=user_id)

        personalized = []
        for doc, score in results:
            # Extract property data from document metadata
            property_data = doc.metadata if hasattr(doc, "metadata") else {}

            # A ruled-out area is a filter, not a weight: the result is
            # removed outright instead of being pushed down the list.
            if declared.excludes_property(property_data):
                continue

            boost = self.calculate_personalization_boost(
                property_data, preferences, personalization_weight, declared
            )

            # Apply boost
            new_score = score * (1.0 + boost.total_boost)
            personalized.append((doc, new_score))

        # Re-sort by new scores - unless the caller asked for an order.
        if not keep_order:
            personalized.sort(key=lambda x: x[1], reverse=True)

        return personalized


# Dependency injection helper
def get_personalization_service(session: AsyncSession) -> PersonalizationService:
    """Get a PersonalizationService instance."""
    return PersonalizationService(session)
