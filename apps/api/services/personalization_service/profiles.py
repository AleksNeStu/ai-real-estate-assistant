"""The behavioural profile of a user and the boost it produces for a property."""

from dataclasses import dataclass, field
from typing import Optional

from db.models import UserPreferenceProfile


@dataclass
class UserPreferences:
    """Extracted user preferences for ranking."""

    user_id: str

    # Location preferences
    preferred_cities: dict[str, float] = field(default_factory=dict)

    # Price preferences
    preferred_price_min: Optional[float] = None
    preferred_price_max: Optional[float] = None

    # Property attributes
    preferred_rooms: list[int] = field(default_factory=list)
    preferred_property_types: list[str] = field(default_factory=list)

    # Amenities
    amenity_weights: dict[str, float] = field(default_factory=dict)

    # Embedding for semantic similarity
    preference_embedding: Optional[bytes] = None

    # Statistics
    view_count: int = 0
    favorite_count: int = 0

    @classmethod
    def from_model(cls, profile: UserPreferenceProfile) -> "UserPreferences":
        """Create UserPreferences from a UserPreferenceProfile model."""
        # Convert list of {"city": x, "weight": y} to dict {city: weight}
        cities_dict: dict[str, float] = {}
        if profile.preferred_cities:
            for item in profile.preferred_cities:
                if isinstance(item, dict) and "city" in item and "weight" in item:
                    cities_dict[item["city"]] = float(item["weight"])

        return cls(
            user_id=str(profile.user_id),
            preferred_cities=cities_dict,
            preferred_price_min=profile.preferred_price_min,
            preferred_price_max=profile.preferred_price_max,
            preferred_rooms=profile.preferred_rooms or [],
            preferred_property_types=profile.preferred_property_types or [],
            amenity_weights=profile.amenity_weights or {},
            preference_embedding=profile.preference_embedding,
            view_count=profile.view_count,
            favorite_count=profile.favorite_count,
        )


@dataclass
class PersonalizationBoost:
    """Personalization boost for a single property."""

    property_id: str
    total_boost: float

    # Component breakdown
    city_boost: float = 0.0
    price_boost: float = 0.0
    rooms_boost: float = 0.0
    type_boost: float = 0.0
    amenity_boost: float = 0.0
    semantic_boost: float = 0.0
    declared_boost: float = 0.0
    listing_boost: float = 0.0
