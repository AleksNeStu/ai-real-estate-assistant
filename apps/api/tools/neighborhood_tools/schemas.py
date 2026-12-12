"""The input and result schemas of the neighborhood quality index."""

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class NeighborhoodQualityInput(BaseModel):
    """Input for neighborhood quality index calculation."""

    property_id: str = Field(description="Property ID to analyze", min_length=1)
    latitude: Optional[float] = Field(None, ge=-90, le=90, description="Latitude coordinate")
    longitude: Optional[float] = Field(None, ge=-180, le=180, description="Longitude coordinate")
    city: Optional[str] = Field(None, description="City name for data enrichment")
    neighborhood: Optional[str] = Field(None, description="Neighborhood name")
    # New optional parameters (Task #40)
    custom_weights: Optional[Dict[str, float]] = Field(
        None, description="Custom weights for scoring factors (must sum to 1.0)"
    )
    compare_to_city_average: bool = Field(
        True, description="Include comparison to city average scores"
    )
    include_pois: bool = Field(True, description="Include nearby POIs for map visualization")


class NeighborhoodQualityResult(BaseModel):
    """
    Result from neighborhood quality index calculation.

    A factor that could not be measured carries no score. The reason it
    carries none is in `components_without_data`, and the components that
    were measured say in their own details which map features they came
    from.
    """

    property_id: str
    overall_score: Optional[float] = None
    # Core factors
    safety_score: Optional[float] = None
    schools_score: Optional[float] = None
    amenities_score: Optional[float] = None
    walkability_score: Optional[float] = None
    green_space_score: Optional[float] = None
    # New factors (Task #40)
    air_quality_score: Optional[float] = None
    noise_level_score: Optional[float] = None
    public_transport_score: Optional[float] = None
    # Detailed breakdown
    score_breakdown: Dict[str, float] = Field(default_factory=dict)
    factor_details: Optional[Dict[str, Any]] = None
    # The factors that could not be measured, and why
    components_without_data: Dict[str, str] = Field(default_factory=dict)
    # City comparison
    city_comparison: Optional[Dict[str, Any]] = None
    # POIs for map
    nearby_pois: Optional[Dict[str, List[Dict[str, Any]]]] = None
    # Metadata
    data_sources: List[str] = Field(default_factory=list)
    data_freshness: Optional[Dict[str, str]] = None
    # Location
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    city: Optional[str] = None
    neighborhood: Optional[str] = None
