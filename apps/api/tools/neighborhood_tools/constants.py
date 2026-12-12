"""The radii and the scoring curves the neighborhood quality index reads.

Every constant here is a measurement rule, not a number that was measured:
the radius says how far from the point a feature is counted, and the curve
says how many of a feature per resident make a place good to live in. A
count on its own means nothing: the same number of schools is a different
fact in a village and in a capital, so the counts measured inside a named
place are scaled by the residents the boundary claims.
"""

from typing import Tuple

# The radius each factor is measured in, when the place is a point.
SCHOOLS_RADIUS_M = 1000
AMENITIES_RADIUS_M = 500
WALKABILITY_RADIUS_M = 500
GREEN_SPACE_RADIUS_M = 1000
SAFETY_RADIUS_M = 1500

# How many of a feature per 10,000 residents make a place good to live
# in. The points are the tool's own scoring function; the counts they are
# read with are the measurement.
SCHOOLS_PER_10K: Tuple[Tuple[float, float], ...] = (
    (0.0, 20.0),
    (1.0, 40.0),
    (2.0, 55.0),
    (3.0, 70.0),
    (5.0, 85.0),
    (8.0, 95.0),
)
AMENITIES_PER_10K: Tuple[Tuple[float, float], ...] = (
    (0.0, 25.0),
    (2.0, 45.0),
    (5.0, 65.0),
    (10.0, 82.0),
    (20.0, 95.0),
)
GREEN_SPACES_PER_10K: Tuple[Tuple[float, float], ...] = (
    (0.0, 25.0),
    (0.2, 45.0),
    (0.5, 65.0),
    (1.0, 82.0),
    (2.0, 95.0),
)
STOPS_PER_10K: Tuple[Tuple[float, float], ...] = (
    (0.0, 25.0),
    (0.5, 45.0),
    (1.5, 65.0),
    (3.0, 82.0),
    (6.0, 95.0),
)
SAFETY_SERVICES_PER_10K: Tuple[Tuple[float, float], ...] = (
    (0.0, 40.0),
    (0.1, 55.0),
    (0.3, 70.0),
    (0.6, 85.0),
    (1.2, 95.0),
)
# The walkability of a named place is the same three parts as the
# walkability around a point: the variety of what is there, how much of
# it there is per resident, and whether the daily needs are covered.
POI_DENSITY_PER_10K: Tuple[Tuple[float, float], ...] = (
    (0.0, 0.0),
    (5.0, 40.0),
    (15.0, 70.0),
    (30.0, 90.0),
    (50.0, 100.0),
)
ESSENTIAL_PER_10K: Tuple[Tuple[float, float], ...] = (
    (0.0, 0.0),
    (0.2, 30.0),
    (0.5, 55.0),
    (1.0, 75.0),
    (2.0, 90.0),
)
