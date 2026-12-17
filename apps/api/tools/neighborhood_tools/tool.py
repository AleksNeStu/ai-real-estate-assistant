"""The neighborhood quality index tool.

The tool itself: the weights it uses, the index it calculates, and the
answer it renders. The factors it reads, the place it measures and the
helpers they share live in the modules beside this one.
"""

import asyncio
from datetime import datetime
from typing import Any, ClassVar, Dict, List, Optional

from langchain_core.tools import BaseTool

from core.security_utils import sanitize_for_log

from ._log import logger
from .constants import GREEN_SPACE_RADIUS_M, SAFETY_RADIUS_M
from .factors import FactorsMixin
from .helpers import HelpersMixin
from .measurement import Measurement, _Place, _point_coordinates
from .place import PlaceMixin
from .schemas import NeighborhoodQualityInput, NeighborhoodQualityResult


class NeighborhoodQualityIndexTool(FactorsMixin, PlaceMixin, HelpersMixin, BaseTool):
    """
    Tool for calculating enhanced neighborhood quality index.

    Calculates comprehensive neighborhood quality score (0-100) based on 8 factors:
    - Safety (15%): Crime data, police stations, emergency services
    - Schools (15%): Nearby educational institutions
    - Amenities (15%): Shops, restaurants, services
    - Walkability (15%): POI density and diversity
    - Green Space (10%): Parks, forests, recreational areas
    - Air Quality (10%): AQI from WAQI/GIOS APIs
    - Noise Level (10%): Estimated from road/railway proximity
    - Public Transport (10%): Bus/tram/metro accessibility
    """

    name: str = "neighborhood_quality_index"
    description: str = (
        "Calculate a comprehensive neighborhood quality score (0-100) "
        "based on safety, schools, amenities, walkability, green space, "
        "air quality, noise level, and public transport. "
        "Input should include property_id and optionally latitude/longitude. "
        "Returns detailed score breakdown, city comparison, and nearby POIs."
    )
    args_schema: type[NeighborhoodQualityInput] = NeighborhoodQualityInput

    # Score weights (rebalanced for 8 factors - Task #40)
    WEIGHT_SAFETY: ClassVar[float] = 0.15
    WEIGHT_SCHOOLS: ClassVar[float] = 0.15
    WEIGHT_AMENITIES: ClassVar[float] = 0.15
    WEIGHT_WALKABILITY: ClassVar[float] = 0.15
    WEIGHT_GREEN_SPACE: ClassVar[float] = 0.10
    WEIGHT_AIR_QUALITY: ClassVar[float] = 0.10
    WEIGHT_NOISE_LEVEL: ClassVar[float] = 0.10
    WEIGHT_PUBLIC_TRANSPORT: ClassVar[float] = 0.10

    # Default weights for validation
    DEFAULT_WEIGHTS: ClassVar[Dict[str, float]] = {
        "safety": 0.15,
        "schools": 0.15,
        "amenities": 0.15,
        "walkability": 0.15,
        "green_space": 0.10,
        "air_quality": 0.10,
        "noise_level": 0.10,
        "public_transport": 0.10,
    }

    # ------------------------------------------------------------------
    # The index as a whole
    # ------------------------------------------------------------------

    @staticmethod
    def _validate_weights(custom_weights: Optional[Dict[str, float]]) -> Dict[str, float]:
        """
        Validate and return weights dictionary.

        Ensures weights sum to 1.0 and contain valid keys.
        """
        if custom_weights is None:
            return NeighborhoodQualityIndexTool.DEFAULT_WEIGHTS.copy()

        # Validate keys
        valid_keys = set(NeighborhoodQualityIndexTool.DEFAULT_WEIGHTS.keys())
        provided_keys = set(custom_weights.keys())

        if not provided_keys.issubset(valid_keys):
            invalid = provided_keys - valid_keys
            logger.warning("Invalid weight keys: %s", sanitize_for_log(invalid))

        # Validate sum
        total = sum(custom_weights.values())
        if abs(total - 1.0) > 0.01:
            logger.warning("Weights sum to %s, normalizing to 1.0", sanitize_for_log(total))
            if total > 0:
                custom_weights = {k: v / total for k, v in custom_weights.items()}
            else:
                return NeighborhoodQualityIndexTool.DEFAULT_WEIGHTS.copy()

        # Merge with defaults for any missing keys
        weights = NeighborhoodQualityIndexTool.DEFAULT_WEIGHTS.copy()
        weights.update(custom_weights)

        return weights

    @staticmethod
    def calculate(
        property_id: str,
        latitude: Optional[float] = None,
        longitude: Optional[float] = None,
        city: Optional[str] = None,
        neighborhood: Optional[str] = None,
        custom_weights: Optional[Dict[str, float]] = None,
        compare_to_city_average: bool = True,
        include_pois: bool = True,
    ) -> NeighborhoodQualityResult:
        """
        Calculate enhanced neighborhood quality index.

        Calculates 8 factor scores with configurable weights:
        - Safety (15%): Enhanced with real data
        - Schools (15%): OSM school count
        - Amenities (15%): OSM POI count
        - Walkability (15%): POI density/diversity
        - Green Space (10%): OSM parks count
        - Air Quality (10%): WAQI API data
        - Noise Level (10%): OSM road/railway proximity
        - Public Transport (10%): OSM stop count

        A place given by coordinates is measured around that point; a
        place given by name is measured inside the boundary the name
        carries. A factor that cannot be measured is left without a
        score, and the overall score is the weighted average of the
        factors that were measured - never the weight of a missing
        factor spent on a number nobody measured.

        Returns NeighborhoodQualityResult with all scores, city comparison, and POIs.
        """

        # Validate and get weights
        weights = NeighborhoodQualityIndexTool._validate_weights(custom_weights)

        if latitude is not None and longitude is not None:
            place = _Place(
                latitude=latitude,
                longitude=longitude,
                city=city,
                neighborhood=neighborhood,
            )
        else:
            place = NeighborhoodQualityIndexTool._resolve_named_place(city, neighborhood)

        # The POIs the counts are read from, so that every score can be
        # traced back to the features behind it.
        pois = NeighborhoodQualityIndexTool._fetch_traceable_pois(place)

        measurements: Dict[str, Measurement] = {
            "safety": NeighborhoodQualityIndexTool._measure_safety(place),
            "schools": NeighborhoodQualityIndexTool._measure_schools(place, pois),
            "amenities": NeighborhoodQualityIndexTool._measure_amenities(place, pois),
            "walkability": NeighborhoodQualityIndexTool._measure_walkability(place, pois),
            "green_space": NeighborhoodQualityIndexTool._measure_green_space(place, pois),
            "air_quality": NeighborhoodQualityIndexTool._measure_air_quality(place),
            "noise_level": NeighborhoodQualityIndexTool._measure_noise(place),
            "public_transport": NeighborhoodQualityIndexTool._measure_transport(place),
        }

        # The factors that were measured, and the ones that were not.
        all_scores = {
            name: measurement.score
            for name, measurement in measurements.items()
            if measurement.score is not None
        }
        components_without_data = {
            name: measurement.details.get("reason", "not measured")
            for name, measurement in measurements.items()
            if measurement.score is None
        }

        # The weighted average of what was measured. The weights of the
        # factors that were not measured are left unspent.
        measured_weight = sum(weights.get(name, 0.0) for name in all_scores)
        overall_score: Optional[float] = None
        if all_scores and measured_weight > 0:
            overall_score = (
                sum(score * weights.get(name, 0.0) for name, score in all_scores.items())
                / measured_weight
            )

        # Build score breakdown with weights
        score_breakdown = {
            "{0}_weighted".format(name): round(score * weights.get(name, 0.0) / measured_weight, 2)
            for name, score in all_scores.items()
        }

        # Build factor details
        factor_details: Dict[str, Any] = {}
        for name, measurement in measurements.items():
            details: Dict[str, Any] = {
                "normalized_score": measurement.score,
                "weight": weights.get(name, 0.0),
                "weighted_score": score_breakdown.get("{0}_weighted".format(name)),
                "measured": measurement.score is not None,
            }
            details.update(measurement.details)
            if measurement.score is None:
                details["data_source"] = measurement.details.get("data_source", "unavailable")
                details["confidence"] = 0.0
            factor_details[name] = details

        # City comparison
        city_comparison = None
        if compare_to_city_average:
            city_comparison = NeighborhoodQualityIndexTool._get_city_comparison(city, all_scores)

        # Nearby POIs
        nearby_pois = None
        if include_pois:
            nearby_pois = NeighborhoodQualityIndexTool._fetch_nearby_pois(place, pois)

        # Data sources
        data_sources = ["osm_overpass_api"]
        if place.is_point:
            data_sources.append("geographic_coordinates")
        else:
            data_sources.append("osm_overpass_area")
        air_quality_source = measurements["air_quality"].details.get("data_source")
        if air_quality_source == "gios":
            data_sources.append("gios_air_quality_api")
        elif air_quality_source == "waqi":
            data_sources.append("waqi_air_quality_api")
        noise_source = measurements["noise_level"].details.get("data_source")
        if noise_source == "gios_noise_register":
            data_sources.append("gios_noise_register_api")

        # Data freshness
        now = datetime.utcnow().isoformat()
        data_freshness = {
            "neighborhood_data": now,
            "air_quality": now,
        }

        return NeighborhoodQualityResult(
            property_id=property_id,
            overall_score=round(overall_score, 1) if overall_score is not None else None,
            safety_score=measurements["safety"].score,
            schools_score=measurements["schools"].score,
            amenities_score=measurements["amenities"].score,
            walkability_score=measurements["walkability"].score,
            green_space_score=measurements["green_space"].score,
            air_quality_score=measurements["air_quality"].score,
            noise_level_score=measurements["noise_level"].score,
            public_transport_score=measurements["public_transport"].score,
            score_breakdown=score_breakdown,
            factor_details=factor_details,
            components_without_data=components_without_data,
            city_comparison=city_comparison,
            nearby_pois=nearby_pois,
            data_sources=data_sources,
            data_freshness=data_freshness,
            latitude=latitude,
            longitude=longitude,
            city=city,
            neighborhood=neighborhood,
        )

    @staticmethod
    def _fetch_traceable_pois(
        place: _Place,
    ) -> Optional[Dict[str, List[Dict[str, Any]]]]:
        """
        The POIs around the point, so that every count can be read back.

        The counts come from the adapter, which asks the provider one
        question per factor. This is the one question that brings the
        features themselves, and it is what lets a score name the places
        it was taken from.
        """
        if not place.is_point:
            return None
        latitude, longitude = _point_coordinates(place)
        try:
            from data.adapters.neighborhood_adapter import get_neighborhood_adapter

            adapter = get_neighborhood_adapter()
            pois = adapter.fetch_pois_within_radius(
                latitude, longitude, radius_m=GREEN_SPACE_RADIUS_M
            )
            if not isinstance(pois, dict):
                return None
            return pois
        except Exception as e:
            logger.warning("The traceable POIs could not be read: %s", sanitize_for_log(e))
            return None

    @staticmethod
    def _get_city_comparison(
        city: Optional[str],
        scores: Dict[str, float],
    ) -> Optional[Dict[str, Any]]:
        """
        Get comparison to city average scores.

        Returns city comparison data or None if city not found.
        """
        if not city or not scores:
            return None

        try:
            from data.city_averages import compare_to_city

            comparison = compare_to_city(city, scores)
            if not comparison:
                return None

            # Calculate overall percentile
            overall_percentile = int(
                sum(c["percentile"] for c in comparison.values()) / len(comparison)
            )

            # Identify better/worse factors
            better_than = [f for f, c in comparison.items() if c["better_than_average"]]
            worse_than = [f for f, c in comparison.items() if not c["better_than_average"]]

            return {
                "city_name": city.title(),
                "city_average_score": sum(c["city_average"] for c in comparison.values())
                / len(comparison),
                "percentile": overall_percentile,
                "better_than": better_than,
                "worse_than": worse_than,
                "factor_comparison": comparison,
            }

        except Exception as e:
            logger.warning("City comparison failed: %s", sanitize_for_log(e))
            return None

    @staticmethod
    def _fetch_nearby_pois(
        place: _Place,
        pois: Optional[Dict[str, List[Dict[str, Any]]]],
    ) -> Optional[Dict[str, List[Dict[str, Any]]]]:
        """
        Fetch nearby POIs for map visualization.

        Returns categorized POIs or None if coordinates missing.
        """
        if not place.is_point:
            return None

        latitude, longitude = _point_coordinates(place)

        try:
            from data.adapters.neighborhood_adapter import get_neighborhood_adapter
            from data.adapters.safety_adapter import get_safety_adapter
            from data.adapters.transport_adapter import get_transport_adapter

            # Fetch POIs from multiple adapters
            neighborhood_adapter = get_neighborhood_adapter()
            transport_adapter = get_transport_adapter()
            safety_adapter = get_safety_adapter()

            # The POIs the counts were read from, when they could be read.
            if pois is None:
                pois = neighborhood_adapter.fetch_pois_within_radius(
                    latitude, longitude, radius_m=GREEN_SPACE_RADIUS_M
                )

            # Get transport stops
            transport_result = transport_adapter.calculate_accessibility_score(latitude, longitude)  # type: ignore[attr-defined]

            # Get safety POIs
            safety_pois = safety_adapter.get_police_stations(
                latitude, longitude, radius_m=SAFETY_RADIUS_M
            )

            # Format for response
            def format_poi(poi: Dict[str, Any], category: str) -> Dict[str, Any]:
                return {
                    "id": str(poi.get("id", "")),
                    "name": poi.get("name"),
                    "type": poi.get("amenity") or poi.get("type") or "unknown",
                    "category": category,
                    "latitude": poi.get("latitude"),
                    "longitude": poi.get("longitude"),
                    "distance_m": poi.get("distance_m"),
                }

            nearby_pois = {
                "schools": [format_poi(p, "school") for p in pois.get("schools", [])],
                "amenities": [format_poi(p, "amenity") for p in pois.get("amenities", [])],
                "green_spaces": [
                    format_poi(p, "green_space") for p in pois.get("green_spaces", [])
                ],
                "transport_stops": [
                    {
                        "id": str(s.id),
                        "name": s.name,
                        "type": s.type,
                        "category": "transport",
                        "latitude": s.latitude,
                        "longitude": s.longitude,
                        "distance_m": s.distance_m,
                    }
                    for s in transport_result.stops[:20]  # type: ignore[attr-defined]  # Limit to 20
                ],
                "police_stations": [
                    {
                        "id": str(p.id),
                        "name": p.name,
                        "type": p.type,
                        "category": "safety",
                        "latitude": p.latitude,
                        "longitude": p.longitude,
                        "distance_m": p.distance_m,
                    }
                    for p in safety_pois
                ],
            }

            return nearby_pois

        except Exception as e:
            logger.warning("Failed to fetch nearby POIs: %s", sanitize_for_log(e))
            return None

    def _run(
        self,
        property_id: str,
        latitude: Optional[float] = None,
        longitude: Optional[float] = None,
        city: Optional[str] = None,
        neighborhood: Optional[str] = None,
        custom_weights: Optional[Dict[str, float]] = None,
        compare_to_city_average: bool = True,
        include_pois: bool = True,
    ) -> str:
        """Execute neighborhood quality calculation."""
        try:
            result = self.calculate(
                property_id=property_id,
                latitude=latitude,
                longitude=longitude,
                city=city,
                neighborhood=neighborhood,
                custom_weights=custom_weights,
                compare_to_city_average=compare_to_city_average,
                include_pois=include_pois,
            )

            def line(key: str, label: str, score: Optional[float], weight: str) -> str:
                if score is None:
                    return "- {0:<17} no score - {1}".format(
                        label,
                        result.components_without_data.get(key, "not measured"),
                    )
                return "- {0:<17} {1:.1f}/100 (Weight: {2})".format(label, score, weight)

            # Format result for display
            formatted = """
Neighborhood Quality Index for Property {result.property_id}:

=== OVERALL SCORE: {overall} ===

Core Factor Scores:
{core}

Environmental & Transport Scores:
{environment}

Score Breakdown (Weighted):
""".format(
                result=result,
                overall=(
                    "{0:.1f}/100".format(result.overall_score)
                    if result.overall_score is not None
                    else "not measured"
                ),
                core="\n".join(
                    [
                        line("safety", "Safety:", result.safety_score, "15%"),
                        line("schools", "Schools:", result.schools_score, "15%"),
                        line("amenities", "Amenities:", result.amenities_score, "15%"),
                        line("walkability", "Walkability:", result.walkability_score, "15%"),
                        line("green_space", "Green Space:", result.green_space_score, "10%"),
                    ]
                ),
                environment="\n".join(
                    [
                        line("air_quality", "Air Quality:", result.air_quality_score, "10%"),
                        line("noise_level", "Noise Level:", result.noise_level_score, "10%"),
                        line(
                            "public_transport",
                            "Public Transport:",
                            result.public_transport_score,
                            "10%",
                        ),
                    ]
                ),
            )

            for key, value in result.score_breakdown.items():
                formatted += "- {0}: {1:.2f}\n".format(key.replace("_", " ").title(), value)

            # City comparison
            if result.city_comparison:
                formatted += """
City Comparison (vs {city}):
- Percentile: {percentile}th
- Better than average: {better}
- Below average: {worse}
""".format(
                    city=result.city_comparison.get("city_name", "City"),
                    percentile=result.city_comparison.get("percentile", "N/A"),
                    better=", ".join(result.city_comparison.get("better_than", [])) or "None",
                    worse=", ".join(result.city_comparison.get("worse_than", [])) or "None",
                )

            formatted += """
Data Sources: {sources}
Location: {city}, {neighborhood}
Coordinates: {latitude}, {longitude}

Rating: {rating}
""".format(
                sources=", ".join(result.data_sources),
                city=result.city or "Unknown",
                neighborhood=result.neighborhood or "Unknown",
                latitude=result.latitude if result.latitude is not None else "N/A",
                longitude=result.longitude if result.longitude is not None else "N/A",
                rating=(
                    NeighborhoodQualityIndexTool._get_rating_label(result.overall_score)
                    if result.overall_score is not None
                    else "not measured"
                ),
            )
            return formatted.strip()

        except Exception as e:
            return "Error calculating neighborhood quality: {0}".format(str(e))

    @staticmethod
    def _get_rating_label(score: float) -> str:
        """Get human-readable rating label."""
        if score >= 85:
            return "Excellent - Highly desirable neighborhood"
        elif score >= 70:
            return "Good - Above average quality"
        elif score >= 55:
            return "Fair - Average neighborhood"
        elif score >= 40:
            return "Poor - Below average quality"
        else:
            return "Very Poor - Significant concerns"

    async def _arun(self, **kwargs: Any) -> str:
        """Async version."""
        return await asyncio.to_thread(self._run, **kwargs)
