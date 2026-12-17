"""
Neighborhood quality index tools.

Provides neighborhood quality scoring based on safety, schools, amenities,
walkability, green space, air quality, noise level, and public transport.

Every score this tool returns is a measurement of named map features. A
factor that could not be measured - no coordinates and no place the map
can resolve, a provider that refused the query, a place that holds none
of the features asked for - comes back as no score, with the reason in the
details. A number with nothing behind it is worse than a hole: a hole says
the answer is missing, and a number says the answer is known.
"""

from ._log import logger
from .constants import (
    AMENITIES_PER_10K,
    AMENITIES_RADIUS_M,
    ESSENTIAL_PER_10K,
    GREEN_SPACE_RADIUS_M,
    GREEN_SPACES_PER_10K,
    POI_DENSITY_PER_10K,
    SAFETY_RADIUS_M,
    SAFETY_SERVICES_PER_10K,
    SCHOOLS_PER_10K,
    SCHOOLS_RADIUS_M,
    STOPS_PER_10K,
    WALKABILITY_RADIUS_M,
)
from .factors import FactorsMixin
from .helpers import HelpersMixin
from .measurement import (
    Measurement,
    _feature_names,
    _measurement_point,
    _Place,
    _point_coordinates,
    _reason,
    _score_from_points,
    _unavailable,
)
from .place import PlaceMixin
from .schemas import NeighborhoodQualityInput, NeighborhoodQualityResult
from .tool import NeighborhoodQualityIndexTool

__all__ = [
    "AMENITIES_PER_10K",
    "AMENITIES_RADIUS_M",
    "ESSENTIAL_PER_10K",
    "FactorsMixin",
    "GREEN_SPACES_PER_10K",
    "GREEN_SPACE_RADIUS_M",
    "HelpersMixin",
    "Measurement",
    "NeighborhoodQualityIndexTool",
    "NeighborhoodQualityInput",
    "NeighborhoodQualityResult",
    "POI_DENSITY_PER_10K",
    "PlaceMixin",
    "SAFETY_RADIUS_M",
    "SAFETY_SERVICES_PER_10K",
    "SCHOOLS_PER_10K",
    "SCHOOLS_RADIUS_M",
    "STOPS_PER_10K",
    "WALKABILITY_RADIUS_M",
    "_Place",
    "_feature_names",
    "_measurement_point",
    "_point_coordinates",
    "_reason",
    "_score_from_points",
    "_unavailable",
    "logger",
]
