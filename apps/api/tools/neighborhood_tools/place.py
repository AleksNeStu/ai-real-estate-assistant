"""The named place: resolved to a boundary the provider knows.

A place given by coordinates is measured around that point; a place given
by name is measured inside the boundary the name carries. The most specific
name is tried first, and the answer says which place was measured.
"""

from typing import Optional

from core.security_utils import sanitize_for_log

from ._log import logger
from .measurement import _Place, _reason


class PlaceMixin:
    """The resolution of a named place to a boundary the provider knows."""

    @staticmethod
    def _resolve_named_place(city: Optional[str], neighborhood: Optional[str]) -> _Place:
        """
        Resolve the place the caller named to a boundary the provider knows.

        The most specific name is tried first: a district is a smaller
        answer than the city it belongs to, and a smaller answer is the
        one the caller asked for. When the most specific name cannot be
        resolved the next one is tried, and the answer says which place
        was measured - a measurement of the city is not a measurement of
        the district, and the reader has to be able to tell.
        """
        from . import NeighborhoodQualityIndexTool

        place = _Place(city=city, neighborhood=neighborhood)

        names = [name for name in (neighborhood, city) if name]
        if not names:
            place.reason = "no place was named and no coordinates were given"
            return place

        last_reason = "the named place could not be resolved to a boundary"
        for name in names:
            try:
                from data.adapters.neighborhood_adapter import get_neighborhood_adapter

                adapter = get_neighborhood_adapter()
                area_pois = adapter.fetch_pois_in_area(name)
            except Exception as e:
                logger.warning(
                    "The place %s could not be measured: %s",
                    sanitize_for_log(name),
                    sanitize_for_log(e),
                )
                last_reason = "the place could not be measured: {0}".format(sanitize_for_log(e))
                continue

            if area_pois.error:
                last_reason = _reason(area_pois.error, "the place could not be resolved")
                continue

            if not isinstance(getattr(area_pois, "schools", None), list):
                last_reason = "the place could not be measured"
                continue

            place.place_name = name
            place.pois = area_pois
            place.reason = None
            if area_pois.area is not None:
                place.population = area_pois.area.population
                place.center = area_pois.area.center
            if not place.population:
                place.population = NeighborhoodQualityIndexTool._population_of_city(city)
            return place

        place.reason = last_reason
        return place

    @staticmethod
    def _population_of_city(city: Optional[str]) -> Optional[int]:
        """
        The residents of a city, from the averages the repository already keeps.

        A boundary that carries no population tag can still be scaled when
        the city it belongs to is one this project knows. The number comes
        from the project's own city table, and the answer says which scale
        was used.
        """
        if not city:
            return None
        try:
            from data.city_averages import get_city_average

            data = get_city_average(city)
            population = data.get("population")
            if isinstance(population, int):
                return population
        except Exception as e:
            logger.warning(
                "The population of %s is unknown: %s", sanitize_for_log(city), sanitize_for_log(e)
            )
        return None
