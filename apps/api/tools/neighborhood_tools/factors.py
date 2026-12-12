"""The factors of the neighborhood quality index, one by one.

Each factor answers the same two questions: what was measured, and where
does the measurement come from. A factor that could not be measured comes
back with no score and the reason why.
"""

from typing import Any, Dict, List, Optional

from core.security_utils import sanitize_for_log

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


class FactorsMixin:
    """
    The factors of the index, one by one.

    Each one answers the same two questions: what was measured, and where
    does the measurement come from.
    """

    @staticmethod
    def _measure_schools(
        place: _Place,
        pois: Optional[Dict[str, List[Dict[str, Any]]]],
    ) -> Measurement:
        """The schools score: how many schools the map holds where the place is."""
        from . import NeighborhoodQualityIndexTool

        if place.is_point:
            count, error = NeighborhoodQualityIndexTool._count_at_point(
                place, "count_schools", SCHOOLS_RADIUS_M
            )
            if error is not None or count is None:
                return _unavailable(error or "the provider could not be asked for the count")
            return Measurement(
                score=NeighborhoodQualityIndexTool._schools_from_count(count),
                details={
                    "data_source": "osm_overpass_api",
                    "measured_at": "the point",
                    "radius_m": SCHOOLS_RADIUS_M,
                    "feature_count": count,
                    "unit": "schools",
                    "features": _feature_names(pois, "schools", SCHOOLS_RADIUS_M),
                },
            )

        area_pois = place.pois
        if area_pois is None:
            return _unavailable(place.reason or "the named place could not be resolved")
        count = len(area_pois.schools)
        if count == 0:
            return _unavailable(
                "the place holds no school",
                measured_at=place.place_name,
                unit="schools",
            )
        score, error = NeighborhoodQualityIndexTool._per_resident_score(
            count, place.population, SCHOOLS_PER_10K
        )
        if error is not None:
            return _unavailable(error, measured_at=place.place_name, feature_count=count)
        return Measurement(
            score=score,
            details={
                "data_source": "osm_overpass_area",
                "measured_at": place.place_name,
                "feature_count": count,
                "unit": "schools per 10,000 residents",
                "per_10k": round(count / (place.population or 1) * 10000, 2),
                "population": place.population,
                "features": [
                    str(poi.get("name")) for poi in area_pois.schools[:25] if poi.get("name")
                ],
            },
        )

    @staticmethod
    def _measure_amenities(
        place: _Place,
        pois: Optional[Dict[str, List[Dict[str, Any]]]],
    ) -> Measurement:
        """The amenities score: how many everyday places the map holds where the place is."""
        from . import NeighborhoodQualityIndexTool

        if place.is_point:
            count, error = NeighborhoodQualityIndexTool._count_at_point(
                place, "count_amenities", AMENITIES_RADIUS_M
            )
            if error is not None or count is None:
                return _unavailable(error or "the provider could not be asked for the count")
            return Measurement(
                score=NeighborhoodQualityIndexTool._amenities_from_count(count),
                details={
                    "data_source": "osm_overpass_api",
                    "measured_at": "the point",
                    "radius_m": AMENITIES_RADIUS_M,
                    "feature_count": count,
                    "unit": "amenities",
                    "features": _feature_names(pois, "amenities", AMENITIES_RADIUS_M),
                },
            )

        area_pois = place.pois
        if area_pois is None:
            return _unavailable(place.reason or "the named place could not be resolved")
        count = len(area_pois.amenities)
        if count == 0:
            return _unavailable(
                "the place holds no everyday amenity",
                measured_at=place.place_name,
                unit="amenities",
            )
        score, error = NeighborhoodQualityIndexTool._per_resident_score(
            count, place.population, AMENITIES_PER_10K
        )
        if error is not None:
            return _unavailable(error, measured_at=place.place_name, feature_count=count)
        return Measurement(
            score=score,
            details={
                "data_source": "osm_overpass_area",
                "measured_at": place.place_name,
                "feature_count": count,
                "unit": "amenities per 10,000 residents",
                "per_10k": round(count / (place.population or 1) * 10000, 2),
                "population": place.population,
                "features": [
                    str(poi.get("name")) for poi in area_pois.amenities[:25] if poi.get("name")
                ],
            },
        )

    @staticmethod
    def _measure_green_space(
        place: _Place,
        pois: Optional[Dict[str, List[Dict[str, Any]]]],
    ) -> Measurement:
        """The green space score: how much green the map holds where the place is."""
        from . import NeighborhoodQualityIndexTool

        if place.is_point:
            count, error = NeighborhoodQualityIndexTool._count_at_point(
                place, "count_green_spaces", GREEN_SPACE_RADIUS_M
            )
            if error is not None or count is None:
                return _unavailable(error or "the provider could not be asked for the count")
            return Measurement(
                score=NeighborhoodQualityIndexTool._green_space_from_count(count),
                details={
                    "data_source": "osm_overpass_api",
                    "measured_at": "the point",
                    "radius_m": GREEN_SPACE_RADIUS_M,
                    "feature_count": count,
                    "unit": "green_spaces",
                    "features": _feature_names(pois, "green_spaces", GREEN_SPACE_RADIUS_M),
                },
            )

        area_pois = place.pois
        if area_pois is None:
            return _unavailable(place.reason or "the named place could not be resolved")
        count = len(area_pois.green_spaces)
        if count == 0:
            return _unavailable(
                "the place holds no green space",
                measured_at=place.place_name,
                unit="green_spaces",
            )
        score, error = NeighborhoodQualityIndexTool._per_resident_score(
            count, place.population, GREEN_SPACES_PER_10K
        )
        if error is not None:
            return _unavailable(error, measured_at=place.place_name, feature_count=count)
        return Measurement(
            score=score,
            details={
                "data_source": "osm_overpass_area",
                "measured_at": place.place_name,
                "feature_count": count,
                "unit": "green spaces per 10,000 residents",
                "per_10k": round(count / (place.population or 1) * 10000, 2),
                "population": place.population,
                "features": [
                    str(poi.get("name")) for poi in area_pois.green_spaces[:25] if poi.get("name")
                ],
            },
        )

    @staticmethod
    def _measure_walkability(
        place: _Place,
        pois: Optional[Dict[str, List[Dict[str, Any]]]],
    ) -> Measurement:
        """The walkability score: what is within reach, and how varied it is."""
        if place.is_point:
            latitude, longitude = _point_coordinates(place)
            try:
                from data.adapters.neighborhood_adapter import get_neighborhood_adapter

                adapter = get_neighborhood_adapter()
                score = round(
                    float(
                        adapter.calculate_walkability(
                            latitude, longitude, radius_m=WALKABILITY_RADIUS_M
                        )
                    ),
                    1,
                )
            except Exception as e:
                logger.warning("Walkability score calculation failed: %s", sanitize_for_log(e))
                return _unavailable(
                    "the provider could not be asked what is within reach: {0}".format(
                        sanitize_for_log(e)
                    )
                )
            features = _feature_names(pois, "all", WALKABILITY_RADIUS_M)
            return Measurement(
                score=score,
                details={
                    "data_source": "osm_overpass_api",
                    "measured_at": "the point",
                    "radius_m": WALKABILITY_RADIUS_M,
                    "feature_count": len(features),
                    "unit": "POIs of every kind",
                    "features": features,
                },
            )

        area_pois = place.pois
        if area_pois is None:
            return _unavailable(place.reason or "the named place could not be resolved")
        total = len(area_pois.all)
        if total == 0:
            return _unavailable(
                "the place holds nothing at all",
                measured_at=place.place_name,
                unit="POIs of every kind",
            )

        amenity_types = {
            poi.get("amenity") or poi.get("shop")
            for poi in area_pois.amenities
            if poi.get("amenity") or poi.get("shop")
        }
        diversity_score = min(100.0, len(amenity_types) * 10.0)

        essential_tags = {"supermarket", "pharmacy", "hospital", "clinic", "bank"}
        essential_count = sum(
            1 for poi in area_pois.amenities if poi.get("amenity") in essential_tags
        )

        if not place.population:
            return _unavailable(
                "the boundary carries no population, so the counts cannot be scaled",
                measured_at=place.place_name,
                feature_count=total,
            )
        per_10k = total / place.population * 10000
        essential_per_10k = essential_count / place.population * 10000
        density_score = _score_from_points(per_10k, POI_DENSITY_PER_10K)
        essential_score = _score_from_points(essential_per_10k, ESSENTIAL_PER_10K)
        score = diversity_score * 0.3 + density_score * 0.4 + essential_score * 0.3

        return Measurement(
            score=round(score, 1),
            details={
                "data_source": "osm_overpass_area",
                "measured_at": place.place_name,
                "feature_count": total,
                "unit": "POIs of every kind, per 10,000 residents",
                "per_10k": round(per_10k, 2),
                "population": place.population,
                "distinct_amenity_types": len(amenity_types),
                "essential_amenities": essential_count,
                "features": [str(poi.get("name")) for poi in area_pois.all[:25] if poi.get("name")],
            },
        )

    @staticmethod
    def _measure_safety(place: _Place) -> Measurement:
        """The safety score: the police and emergency services the map holds."""
        if place.is_point:
            try:
                from data.adapters.safety_adapter import get_safety_adapter

                adapter = get_safety_adapter()
                result = adapter.get_safety_score(
                    place.latitude,
                    place.longitude,
                    place.city,
                    place.neighborhood,
                    radius_m=SAFETY_RADIUS_M,
                )
                score = round(result.score, 1)
                details = {
                    "raw_value": result.police_stations_nearby + result.emergency_services_nearby,
                    "unit": "safety services",
                    "normalized_score": score,
                    "data_source": result.data_source,
                    "confidence": result.confidence,
                    "measured_at": "the point",
                    "radius_m": SAFETY_RADIUS_M,
                    "police_stations_nearby": result.police_stations_nearby,
                    "emergency_services_nearby": result.emergency_services_nearby,
                    "features": [poi.name for poi in result.pois if poi.name][:25],
                }
            except Exception as e:
                logger.warning("Safety score calculation failed: %s", sanitize_for_log(e))
                return _unavailable(
                    "the provider could not be asked for the safety services: {0}".format(
                        sanitize_for_log(e)
                    )
                )

            return Measurement(score=score, details=details)

        try:
            from data.adapters.safety_adapter import get_safety_adapter

            if not place.place_name:
                return _unavailable(place.reason or "no place was named")

            adapter = get_safety_adapter()
            area_safety = adapter.fetch_safety_pois_in_area(place.place_name)
        except Exception as e:
            logger.warning("Safety services could not be counted: %s", sanitize_for_log(e))
            return _unavailable(
                "the safety services of the place could not be counted: {0}".format(
                    sanitize_for_log(e)
                )
            )

        if area_safety.error:
            return _unavailable(
                "the safety services of the place could not be counted: {0}".format(
                    _reason(area_safety.error, "the place could not be resolved")
                ),
                measured_at=place.place_name,
            )

        police = sum(1 for poi in area_safety.pois if poi.type == "police")
        emergency = len(area_safety.pois) - police
        if not area_safety.pois:
            return _unavailable(
                "the place holds no police station and no emergency service",
                measured_at=place.place_name,
                police_stations_nearby=0,
                emergency_services_nearby=0,
            )
        if not place.population:
            return _unavailable(
                "the boundary carries no population, so the counts cannot be scaled",
                measured_at=place.place_name,
                police_stations_nearby=police,
                emergency_services_nearby=emergency,
            )

        per_10k = (police + emergency) / place.population * 10000
        score = _score_from_points(per_10k, SAFETY_SERVICES_PER_10K)
        return Measurement(
            score=round(score, 1),
            details={
                "data_source": "osm_overpass_area",
                "measured_at": place.place_name,
                "feature_count": len(area_safety.pois),
                "unit": "safety services per 10,000 residents",
                "per_10k": round(per_10k, 2),
                "population": place.population,
                "police_stations_nearby": police,
                "emergency_services_nearby": emergency,
                "features": [poi.name for poi in area_safety.pois if poi.name][:25],
            },
        )

    @staticmethod
    def _measure_air_quality(place: _Place) -> Measurement:
        """The air quality score: the station the provider reads for the place."""
        # A named place is measured at the centre of its boundary: the
        # centre is a real point on the map, and the answer says so.
        measurement_point = _measurement_point(place)
        if measurement_point is None:
            return _unavailable(
                "the boundary carries no centre, so no air quality station can be read",
                measured_at=place.place_name,
            )
        latitude, longitude = measurement_point

        try:
            from data.adapters.air_quality_adapter import get_air_quality_adapter

            adapter = get_air_quality_adapter()
            result = adapter.get_aqi_score(latitude, longitude, place.city)
            score = round(result.score, 1)
            details = {
                "raw_value": result.aqi_value,
                "unit": "AQI",
                "normalized_score": score,
                "data_source": result.data_source,
                "confidence": result.confidence,
                "pm25": result.pm25,
                "pm10": result.pm10,
                "station_name": result.station_name,
                # The register's terms ask for the source to be named, so the
                # attribution travels with the measurement.
                "attribution": result.attribution,
                "official_index": result.official_index,
                "official_category": result.official_category,
            }
        except Exception as e:
            logger.warning("Air quality calculation failed: %s", sanitize_for_log(e))
            return _unavailable(
                "the air quality provider could not be read: {0}".format(sanitize_for_log(e))
            )

        if not place.is_point:
            details["measured_at"] = "the centre of {0}".format(place.place_name)
        return Measurement(score=score, details=details)

    @staticmethod
    def _measure_noise(place: _Place) -> Measurement:
        """The noise score: what is loud around the place."""
        measurement_point = _measurement_point(place)
        if measurement_point is None:
            return _unavailable(
                "noise is measured around a point, and the boundary carries no centre",
                measured_at=place.place_name,
            )
        latitude, longitude = measurement_point

        try:
            from data.adapters.noise_adapter import get_noise_adapter

            adapter = get_noise_adapter()
            result = adapter.estimate_noise_level(latitude, longitude)
            score = round(result.score, 1)
            measured = result.data_source == adapter.GIOS_DATA_SOURCE
            details: Dict[str, Any] = {
                "raw_value": result.estimated_db,
                "unit": "dB (measured)" if measured else "dB (estimated)",
                "normalized_score": score,
                "data_source": result.data_source,
                "confidence": result.confidence,
                "noise_sources_count": len(result.noise_sources),
                "features": [
                    getattr(source, "name", None)
                    for source in result.noise_sources
                    if getattr(source, "name", None)
                ][:25],
            }
            if getattr(result, "attribution", None):
                details["attribution"] = result.attribution
            if getattr(result, "measured_at", None):
                details["measured_at"] = result.measured_at
            if getattr(result, "measured_place", None):
                details["measured_place"] = result.measured_place
            measurement_distance = getattr(result, "measurement_distance_km", None)
            if measurement_distance is not None:
                details["measurement_distance_km"] = round(measurement_distance, 2)
        except Exception as e:
            logger.warning("Noise level calculation failed: %s", sanitize_for_log(e))
            return _unavailable(
                "the noise sources could not be read: {0}".format(sanitize_for_log(e))
            )

        if not place.is_point:
            details["measured_at"] = "the centre of {0}".format(place.place_name)
        return Measurement(score=score, details=details)

    @staticmethod
    def _measure_transport(place: _Place) -> Measurement:
        """The public transport score: the stops the map holds where the place is."""
        from . import NeighborhoodQualityIndexTool

        if place.is_point:
            latitude, longitude = _point_coordinates(place)
            try:
                from data.adapters.transport_adapter import get_transport_adapter

                adapter = get_transport_adapter()
                result = adapter.get_full_result(latitude, longitude)
                score = round(float(result.score), 1)
                details = {
                    "raw_value": result.total_stops,
                    "unit": "stops",
                    "normalized_score": score,
                    "data_source": result.data_source,
                    "confidence": result.confidence,
                    "measured_at": "the point",
                    "stops_by_type": result.stops_by_type,
                    "features": [stop.name for stop in result.stops if stop.name][:25],
                }
            except Exception as e:
                logger.warning("Transport calculation failed: %s", sanitize_for_log(e))
            else:
                return Measurement(score=score, details=details)

            # The richer answer could not be read. The adapter still has
            # its own score, which it computes from the same stops, so
            # the factor is still a measurement - it just cannot name
            # the stops it was taken from. The count is asked for on its
            # own, so the reader still knows how many stops the score
            # was taken from.
            try:
                from data.adapters.transport_adapter import get_transport_adapter

                adapter = get_transport_adapter()
                score = round(
                    float(adapter.calculate_accessibility_score(latitude, longitude)),
                    1,
                )
            except Exception as e:
                logger.warning("Transport calculation failed: %s", sanitize_for_log(e))
                return _unavailable(
                    "the transport stops could not be counted: {0}".format(sanitize_for_log(e))
                )

            count: Optional[int] = None
            try:
                counted = adapter.count_stops(latitude, longitude)
                if isinstance(counted, int) and not isinstance(counted, bool):
                    count = counted
            except Exception as e:
                logger.warning("The transport stops could not be counted: %s", sanitize_for_log(e))

            return Measurement(
                score=score,
                details={
                    "data_source": "osm_overpass_api",
                    "measured_at": "the point",
                    "unit": "stops",
                    "feature_count": count,
                    "features": [],
                    "stops_listed": False,
                    "note": "the adapter's own accessibility score; the stops could not be listed",
                },
            )

        try:
            from data.adapters.transport_adapter import get_transport_adapter

            if not place.place_name:
                return _unavailable(place.reason or "no place was named")

            adapter = get_transport_adapter()
            stops, error = adapter.fetch_transport_pois_in_area(place.place_name)
        except Exception as e:
            logger.warning("Transport stops could not be counted: %s", sanitize_for_log(e))
            return _unavailable(
                "the transport stops of the place could not be counted: {0}".format(
                    sanitize_for_log(e)
                )
            )

        if error:
            return _unavailable(
                "the transport stops of the place could not be counted: {0}".format(
                    _reason(error, "the place could not be resolved")
                ),
                measured_at=place.place_name,
            )
        if not stops:
            return _unavailable(
                "the place holds no transport stop",
                measured_at=place.place_name,
                unit="stops",
            )
        if not place.population:
            return _unavailable(
                "the boundary carries no population, so the counts cannot be scaled",
                measured_at=place.place_name,
                feature_count=len(stops),
            )

        per_10k = len(stops) / place.population * 10000
        score = _score_from_points(per_10k, STOPS_PER_10K)
        return Measurement(
            score=round(score, 1),
            details={
                "data_source": "osm_overpass_area",
                "measured_at": place.place_name,
                "feature_count": len(stops),
                "unit": "stops per 10,000 residents",
                "per_10k": round(per_10k, 2),
                "population": place.population,
                "stops_by_type": NeighborhoodQualityIndexTool._stops_by_type(stops),
                "features": [stop.name for stop in stops if stop.name][:25],
            },
        )
