"""The conversion of a listing into the document the catalogue holds."""

import logging
from datetime import datetime
from typing import Any, Dict, Optional

import pandas as pd
from langchain_core.documents import Document

from data.schemas import Property

from .base import ChromaStoreBase

logger = logging.getLogger(__name__)


class DocumentMixin(ChromaStoreBase):
    """The conversion of a listing into a catalogue document."""

    def property_to_document(self, prop: Property) -> Document:
        """
        Convert Property to LangChain Document.

        Args:
            property: Property instance

        Returns:
            Document with property text and metadata
        """
        # Create comprehensive text representation
        text = prop.to_search_text()

        # Create metadata (must be JSON-serializable)
        def _nf(x: Any) -> Optional[float]:
            return float(x) if (x is not None and not pd.isna(x)) else None

        def _ni(x: Any) -> Optional[int]:
            if x is None or pd.isna(x):
                return None
            try:
                return int(float(x))
            except (TypeError, ValueError):
                return None

        raw_energy = getattr(prop, "energy_cert", None) or getattr(prop, "energy_rating", None)
        energy_cert = str(raw_energy).strip() if raw_energy is not None else None
        if energy_cert == "":
            energy_cert = None

        metadata: Dict[str, Any] = {
            "id": prop.id or "unknown",
            "country": getattr(prop, "country", None),
            "region": getattr(prop, "region", None),
            "city": prop.city,
            "district": getattr(prop, "district", None),
            "price": _nf(prop.price),
            "rooms": (_nf(prop.rooms) or 0.0),
            "bathrooms": (_nf(prop.bathrooms) or 0.0),
            "price_per_sqm": _nf(getattr(prop, "price_per_sqm", None)),
            "currency": getattr(prop, "currency", None),
            "has_parking": prop.has_parking,
            "has_garden": prop.has_garden,
            "has_pool": prop.has_pool,
            "has_garage": prop.has_garage,
            "has_elevator": prop.has_elevator,
            "property_type": (
                prop.property_type.value
                if hasattr(prop.property_type, "value")
                else str(prop.property_type)
            ),
            "listing_type": (
                prop.listing_type.value
                if hasattr(prop.listing_type, "value")
                else str(prop.listing_type)
            ),
            "source_url": prop.source_url or "",
            # The source and the moment the listing arrived are what the
            # deployment's own panel counts: without them the catalogue can
            # only say how much it holds, not where it came from or how fresh
            # it is.
            "source_platform": getattr(prop, "source_platform", None) or "",
            "scraped_at": getattr(prop, "scraped_at", None) or "",
            "lat": _nf(getattr(prop, "latitude", None)),
            "lon": _nf(getattr(prop, "longitude", None)),
            "year_built": _ni(getattr(prop, "year_built", None)),
            "energy_cert": energy_cert,
        }

        # The title, the address and the description are what the card shows.
        # Without them in the metadata a search result carries a null title
        # and the interface falls back to "Untitled Property" - the catalogue
        # looks like a list of numbers instead of a list of homes.
        for key in ("title", "address", "description"):
            value = getattr(prop, key, None)
            if isinstance(value, str) and value.strip():
                metadata[key] = value.strip()

        floor = _ni(getattr(prop, "floor", None))
        if floor is not None:
            metadata["floor"] = floor
        total_floors = _ni(getattr(prop, "total_floors", None))
        if total_floors is not None:
            metadata["total_floors"] = total_floors

        # Add optional fields if present
        if prop.neighborhood:
            metadata["neighborhood"] = prop.neighborhood

        if prop.area_sqm is not None and not pd.isna(prop.area_sqm):
            metadata["area_sqm"] = float(prop.area_sqm)

        if prop.price_per_sqm is not None and not pd.isna(prop.price_per_sqm):
            metadata["price_per_sqm"] = float(prop.price_per_sqm)

        if prop.negotiation_rate:
            metadata["negotiation_rate"] = (
                prop.negotiation_rate.value
                if hasattr(prop.negotiation_rate, "value")
                else str(prop.negotiation_rate)
            )

        # Sanitize metadata: only primitives (str, int, float, bool, None); convert datetimes
        def _sanitize_val(v: Any) -> Any:
            try:
                if v is None:
                    return None
                if isinstance(v, float):
                    if pd.isna(v) or v != v:
                        return None
                    return float(v)
                if isinstance(v, (str, int, bool)):
                    return v
                if isinstance(v, (datetime, pd.Timestamp)):
                    return v.isoformat()
                # lists/dicts or other complex types are not allowed in Chroma metadata
            except Exception:
                return None

        sanitized = {}
        for k, v in metadata.items():
            sv = _sanitize_val(v)
            if sv is not None:
                sanitized[k] = sv

        metadata = sanitized

        return Document(page_content=text, metadata=metadata)
