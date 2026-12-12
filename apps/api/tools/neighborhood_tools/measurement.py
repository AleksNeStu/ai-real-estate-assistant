"""The place a measurement is taken at, and the measurement itself.

A factor of the index is a score and the map features behind it. A factor
that could not be measured carries no score, and carries the reason why
instead: a number with nothing behind it is worse than a hole.
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple


@dataclass
class Measurement:
    """One factor of the index: the score, and the map features behind it."""

    score: Optional[float] = None
    details: Dict[str, Any] = field(default_factory=dict)


@dataclass
class _Place:
    """
    Where the measurement is taken: a point on the map, or a named place.

    The two are not interchangeable. Around a point the factors are
    measured in a radius; inside a named place they are measured within
    the boundary the name carries. Either way the answer says which.
    """

    latitude: Optional[float] = None
    longitude: Optional[float] = None
    city: Optional[str] = None
    neighborhood: Optional[str] = None
    # The named place, resolved to a boundary the provider knows.
    place_name: Optional[str] = None
    population: Optional[int] = None
    center: Optional[Tuple[float, float]] = None
    pois: Optional[Any] = None
    reason: Optional[str] = None

    @property
    def is_point(self) -> bool:
        """Whether the place is a point the radius queries can use."""
        return self.latitude is not None and self.longitude is not None


def _point_coordinates(place: _Place) -> Tuple[float, float]:
    """
    The coordinates of a point place.

    The place knows whether it is a point, but a reader of the code does not:
    this is where the coordinates are read as the numbers they are.

    Args:
        place: The place the measurement is taken at.

    Returns:
        The latitude and the longitude.

    Raises:
        ValueError: When the place carries no coordinates. A caller that has
            already checked `is_point` never reaches it.
    """
    if place.latitude is None or place.longitude is None:
        raise ValueError("the place carries no coordinates")
    return place.latitude, place.longitude


def _measurement_point(place: _Place) -> Optional[Tuple[float, float]]:
    """
    The point a measurement is taken at.

    A point place is measured at its own coordinates; a named place is
    measured at the centre of its boundary, because the centre is a real
    point on the map.

    Args:
        place: The place the measurement is taken at.

    Returns:
        The latitude and the longitude, or None when the place carries
        neither its own coordinates nor a centre.
    """
    if place.latitude is not None and place.longitude is not None:
        return place.latitude, place.longitude
    return place.center


def _unavailable(reason: str, **extra: Any) -> Measurement:
    """No score, and the reason there is none."""
    details: Dict[str, Any] = {"data_source": "unavailable", "reason": reason}
    details.update(extra)
    return Measurement(score=None, details=details)


def _reason(value: Any, fallback: str) -> str:
    """A reason a reader can read, whatever the adapter answered with."""
    return value if isinstance(value, str) and value else fallback


def _score_from_points(value: float, points: Tuple[Tuple[float, float], ...]) -> float:
    """
    Read a score off a curve, interpolating between the points it names.

    The curve is the tool's own: it says how many of a feature per
    resident make a place good, and it is a scoring function, not a
    measurement. The measurement is the count the curve is read with.
    """
    if value <= points[0][0]:
        return points[0][1]
    for (low_value, low_score), (high_value, high_score) in zip(points, points[1:], strict=False):
        if value <= high_value:
            span = high_value - low_value
            if span <= 0:
                return high_score
            ratio = (value - low_value) / span
            return low_score + ratio * (high_score - low_score)
    return points[-1][1]


def _feature_names(
    pois: Optional[Dict[str, List[Dict[str, Any]]]],
    category: str,
    radius_m: int,
) -> List[str]:
    """The names of the features a count was taken from, so the count can be read back."""
    if not pois or not isinstance(pois, dict):
        return []
    names: List[str] = []
    for poi in pois.get(category) or []:
        if not isinstance(poi, dict):
            continue
        distance = poi.get("distance_m")
        if distance is not None and distance > radius_m:
            continue
        name = poi.get("name")
        if name:
            names.append(str(name))
    return names[:25]
