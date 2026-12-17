"""Saved search, collection, favorite and filter preset schemas."""

from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

# Saved Search Schemas
AlertFrequencyType = Literal["instant", "daily", "weekly", "none"]


class SavedSearchCreate(BaseModel):
    """Schema for creating a saved search."""

    name: str = Field(..., min_length=1, max_length=255, description="Search name")
    description: Optional[str] = Field(None, max_length=1000, description="Search description")
    filters: dict[str, Any] = Field(
        default_factory=dict,
        description="Search filters (city, min_price, max_price, etc.)",
    )
    alert_frequency: AlertFrequencyType = Field(default="daily", description="Alert frequency")
    notify_on_new: bool = Field(default=True, description="Notify on new properties")
    notify_on_price_drop: bool = Field(default=True, description="Notify on price drops")


class SavedSearchUpdate(BaseModel):
    """Schema for updating a saved search."""

    name: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = Field(None, max_length=1000)
    filters: Optional[dict[str, Any]] = None
    alert_frequency: Optional[AlertFrequencyType] = None
    is_active: Optional[bool] = None
    notify_on_new: Optional[bool] = None
    notify_on_price_drop: Optional[bool] = None


class SavedSearchResponse(BaseModel):
    """Schema for saved search response."""

    id: str
    user_id: str
    name: str
    description: Optional[str] = None
    filters: dict[str, Any]
    alert_frequency: str
    is_active: bool
    notify_on_new: bool
    notify_on_price_drop: bool
    created_at: datetime
    updated_at: datetime
    last_used_at: Optional[datetime] = None
    use_count: int = 0

    model_config = {"from_attributes": True}


class SavedSearchListResponse(BaseModel):
    """Schema for list of saved searches."""

    items: list[SavedSearchResponse]
    total: int


# Collection Schemas
class CollectionCreate(BaseModel):
    """Schema for creating a collection."""

    name: str = Field(..., min_length=1, max_length=255, description="Collection name")
    description: Optional[str] = Field(None, max_length=1000, description="Collection description")


class CollectionUpdate(BaseModel):
    """Schema for updating a collection."""

    name: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = Field(None, max_length=1000)


class CollectionResponse(BaseModel):
    """Schema for collection response."""

    id: str
    user_id: str
    name: str
    description: Optional[str] = None
    is_default: bool = False
    created_at: datetime
    updated_at: datetime
    favorite_count: int = 0  # Computed field

    model_config = {"from_attributes": True}


class CollectionListResponse(BaseModel):
    """Schema for list of collections."""

    items: list[CollectionResponse]
    total: int


# Favorite Schemas
class FavoriteCreate(BaseModel):
    """Schema for creating a favorite."""

    property_id: str = Field(..., min_length=1, max_length=255, description="Property ID")
    collection_id: Optional[str] = Field(None, description="Optional collection ID")
    notes: Optional[str] = Field(None, max_length=2000, description="User notes about property")


class FavoriteUpdate(BaseModel):
    """Schema for updating a favorite."""

    collection_id: Optional[str] = None  # None means "uncategorized"
    notes: Optional[str] = Field(None, max_length=2000)


class FavoriteResponse(BaseModel):
    """Schema for favorite response (without property data)."""

    id: str
    user_id: str
    property_id: str
    collection_id: Optional[str] = None
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class FavoriteWithPropertyResponse(BaseModel):
    """Schema for favorite response with full property data from ChromaDB."""

    id: str
    user_id: str
    property_id: str
    collection_id: Optional[str] = None
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    property: Optional[dict[str, Any]] = None  # Full property data from ChromaDB
    is_available: bool = True  # False if property no longer exists in ChromaDB

    model_config = {"from_attributes": True}


class FavoriteListResponse(BaseModel):
    """Schema for list of favorites."""

    items: list[FavoriteWithPropertyResponse]
    total: int
    unavailable_count: int = 0  # Count of properties no longer in ChromaDB


class FavoriteCheckResponse(BaseModel):
    """Schema for checking if a property is favorited."""

    is_favorited: bool
    favorite_id: Optional[str] = None
    collection_id: Optional[str] = None
    notes: Optional[str] = None


# =============================================================================
# Filter Preset Schemas (Task #75: Advanced Filter Presets)
# =============================================================================


class FilterPresetCreate(BaseModel):
    """Schema for creating a filter preset."""

    name: str = Field(..., min_length=1, max_length=255, description="Preset name")
    description: Optional[str] = Field(None, max_length=1000, description="Preset description")
    filters: dict[str, Any] = Field(
        default_factory=dict,
        description="Filter configuration (city, min_price, max_price, rooms, etc.)",
    )
    is_default: bool = Field(default=False, description="Set as default preset")


class FilterPresetUpdate(BaseModel):
    """Schema for updating a filter preset."""

    name: Optional[str] = Field(None, min_length=1, max_length=255)
    description: Optional[str] = Field(None, max_length=1000)
    filters: Optional[dict[str, Any]] = None
    is_default: Optional[bool] = None


class FilterPresetResponse(BaseModel):
    """Schema for filter preset response."""

    id: str
    user_id: str
    name: str
    description: Optional[str] = None
    filters: dict[str, Any]
    is_default: bool
    last_used_at: Optional[datetime] = None
    use_count: int = 0
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class FilterPresetListResponse(BaseModel):
    """Schema for paginated list of filter presets."""

    items: list[FilterPresetResponse]
    total: int
