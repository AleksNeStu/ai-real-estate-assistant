"""
Reading the structured filters out of a free-text query.

The price, the number of rooms, the city, the year, the amenities and the
energy class are extracted with the patterns the keyword module carries.
"""

from typing import Any, Dict

from .base import QueryAnalyzerBase


class QueryFilterMixin(QueryAnalyzerBase):
    """
    The filter half of the analyzer: what the query asks for, in fields.
    """

    def _extract_filters(self, query: str) -> Dict[str, Any]:
        """Extract structured filters from query."""
        filters: Dict[str, Any] = {}

        # Extract year
        year_match = self.YEAR_PATTERN.search(query)
        year_val = None
        if year_match:
            year_val = int(year_match.group(1))
            filters["year_built_min"] = year_val

        # Extract price
        prices = self.PRICE_PATTERN.findall(query)
        if prices:
            # Clean and convert
            price_values = []
            for p in prices:
                try:
                    val = float(p.replace("$", "").replace(",", ""))
                    # Filter out the year value if it was captured as a price
                    if year_val and abs(val - year_val) < 0.1:
                        continue
                    price_values.append(val)
                except ValueError:
                    continue

            if len(price_values) == 1:
                filters["max_price"] = price_values[0]
            elif len(price_values) >= 2:
                filters["min_price"] = min(price_values)
                filters["max_price"] = max(price_values)

        # Extract number of rooms
        rooms_match = self.ROOMS_PATTERN.search(query)
        if rooms_match:
            filters["rooms"] = int(rooms_match.group(1))

        # Extract city
        city_match = self.CITY_PATTERN.search(query)
        if city_match:
            city_str = city_match.group(0).lower()
            found_city = None
            for canonical, variants in self.CITY_VARIANTS.items():
                if any(v in city_str for v in variants):
                    found_city = canonical
                    break

            if found_city:
                filters["city"] = found_city
            else:
                filters["city"] = city_match.group(1).title()

        # Extract amenities
        query_lower = query.lower()
        if any(kw in query_lower for kw in self.PARKING_KEYWORDS):
            filters["has_parking"] = True
            filters["must_have_parking"] = True
        if any(kw in query_lower for kw in self.GARDEN_KEYWORDS):
            filters["has_garden"] = True
        if any(kw in query_lower for kw in self.POOL_KEYWORDS):
            filters["has_pool"] = True
        if any(kw in query_lower for kw in self.FURNISHED_KEYWORDS):
            filters["is_furnished"] = True
        if any(kw in query_lower for kw in self.ELEVATOR_KEYWORDS):
            filters["must_have_elevator"] = True
            filters["has_elevator"] = True

        # Extract energy
        energy_match = self.ENERGY_PATTERN.search(query)
        if energy_match:
            filters["energy_ratings"] = [energy_match.group(1).upper()]

        return filters
