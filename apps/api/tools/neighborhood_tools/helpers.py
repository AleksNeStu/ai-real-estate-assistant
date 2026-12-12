"""The helpers the factors of the neighborhood quality index share.

The counts are asked for one factor at a time, and the counts are read off
the tool's own curves: how many of a feature around a point, and how many
per resident inside a named place.
"""

from typing import Any, Dict, List, Optional, Tuple

from core.security_utils import sanitize_for_log

from ._log import logger
from .measurement import _Place, _score_from_points


class HelpersMixin:
    """The counting and scoring helpers the factors share."""

    @staticmethod
    def _count_at_point(
        place: _Place,
        method_name: str,
        radius_m: int,
    ) -> Tuple[Optional[int], Optional[str]]:
        """Ask the adapter how many features of a kind lie around the point."""
        try:
            from data.adapters.neighborhood_adapter import get_neighborhood_adapter

            adapter = get_neighborhood_adapter()
            count = getattr(adapter, method_name)(
                place.latitude, place.longitude, radius_m=radius_m
            )
            return int(count), None
        except Exception as e:
            logger.warning("%s failed: %s", method_name, sanitize_for_log(e))
            return None, "the provider could not be asked for the {0} nearby: {1}".format(
                method_name.replace("count_", "").replace("_", " "),
                sanitize_for_log(e),
            )

    @staticmethod
    def _per_resident_score(
        count: int,
        population: Optional[int],
        curve: Tuple[Tuple[float, float], ...],
    ) -> Tuple[Optional[float], Optional[str]]:
        """Read a count of features per resident off a curve."""
        if not population:
            return None, (
                "the boundary carries no population, so the count of {0} cannot be scaled".format(
                    count
                )
            )
        per_10k = count / population * 10000
        return round(_score_from_points(per_10k, curve), 1), None

    @staticmethod
    def _schools_from_count(count: int) -> float:
        """The schools score of a neighbourhood: how many schools are within a kilometre."""
        if count == 0:
            return 30.0
        if count <= 2:
            return 30.0 + (count * 10)
        if count <= 5:
            return 50.0 + ((count - 2) * 10)
        return min(95.0, 70.0 + ((count - 5) * 5))

    @staticmethod
    def _amenities_from_count(count: int) -> float:
        """The amenities score of a neighbourhood: how many everyday places are within 500 m."""
        if count == 0:
            return 40.0
        if count <= 5:
            return 40.0 + (count * 4)
        if count <= 15:
            return 60.0 + ((count - 5) * 2)
        if count <= 30:
            return 80.0 + ((count - 15) * 1)
        return min(98.0, 85.0 + ((count - 30) * 0.5))

    @staticmethod
    def _green_space_from_count(count: int) -> float:
        """The green space score of a neighbourhood: how much green is within a kilometre."""
        if count == 0:
            return 30.0
        if count == 1:
            return 50.0
        if count <= 3:
            return 65.0 + (count - 2) * 7.5
        if count <= 5:
            return 80.0 + (count - 4) * 5
        return min(98.0, 85.0 + (count - 6) * 2)

    @staticmethod
    def _stops_by_type(stops: List[Any]) -> Dict[str, int]:
        """How many stops of every kind the place holds."""
        counts: Dict[str, int] = {}
        for stop in stops:
            kind = getattr(stop, "type", "unknown")
            counts[kind] = counts.get(kind, 0) + 1
        return counts
