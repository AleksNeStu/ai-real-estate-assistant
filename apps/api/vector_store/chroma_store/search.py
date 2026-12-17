"""The filters, the search and the retriever of the vector store."""

import logging
import math
from typing import Any, Dict, List, Optional

from langchain_core.callbacks import CallbackManagerForRetrieverRun
from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever

from core.security_utils import sanitize_for_log

from . import runtime
from .base import ChromaStoreBase

logger = logging.getLogger(__name__)


class SearchMixin(ChromaStoreBase):
    """The search the store answers."""

    def _build_chroma_filter(self, filters: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Build ChromaDB filter dictionary from user filters.

        Args:
            filters: Dictionary of filters from QueryAnalysis or SearchCriteria

        Returns:
            ChromaDB compatible filter dict or None
        """
        if not filters:
            return None

        conditions = []

        # City (Case insensitive handled by query analyzer normalization,
        # but Chroma is exact match. We rely on metadata being normalized)
        if "city" in filters:
            conditions.append({"city": filters["city"]})

        # Price Range
        if "min_price" in filters:
            conditions.append({"price": {"$gte": float(filters["min_price"])}})
        if "max_price" in filters:
            conditions.append({"price": {"$lte": float(filters["max_price"])}})

        # Rooms (treat as minimum)
        if "rooms" in filters:
            conditions.append({"rooms": {"$gte": float(filters["rooms"])}})

        # Year Built
        if "year_built_min" in filters:
            conditions.append({"year_built": {"$gte": int(filters["year_built_min"])}})
        if "year_built_max" in filters:
            conditions.append({"year_built": {"$lte": int(filters["year_built_max"])}})

        # Amenities (Booleans)
        for key in [
            "has_parking",
            "has_garden",
            "has_pool",
            "has_elevator",
            "has_garage",
            "has_bike_room",
            "is_furnished",
            "pets_allowed",
            "has_balcony",
        ]:
            if filters.get(key) is True:
                conditions.append({key: True})
            elif filters.get(key) is False:
                conditions.append({key: False})

        # Energy Ratings
        if "energy_ratings" in filters and filters["energy_ratings"]:
            ratings = filters["energy_ratings"]
            if len(ratings) == 1:
                conditions.append({"energy_cert": ratings[0]})
            else:
                conditions.append({"energy_cert": {"$in": ratings}})

        # Property Type
        if "property_type" in filters:
            ptype = filters["property_type"]
            val = ptype.value if hasattr(ptype, "value") else str(ptype)
            conditions.append({"property_type": val})

        # Rent or sale: a rent and a sale price never answer the same search.
        if filters.get("listing_type"):
            ltype = filters["listing_type"]
            conditions.append(
                {"listing_type": ltype.value if hasattr(ltype, "value") else str(ltype)}
            )

        if not conditions:
            return None

        if len(conditions) == 1:
            return conditions[0]

        return {"$and": conditions}

    def search(
        self, query: str, k: int = 5, filter: Optional[Dict[str, Any]] = None, **kwargs: Any
    ) -> List[tuple[Document, float]]:
        """
        Search for properties by semantic similarity.

        Args:
            query: Search query
            k: Number of results to return
            filter: Optional metadata filter (Chroma format or user format)
            **kwargs: Additional search parameters

        Returns:
            List of (Document, score) tuples
        """
        try:
            vector_store = self._get_vector_store()
            # We trust the lock to handle concurrency with indexing
            if vector_store is not None:
                # Build filter if it looks like user filters (flat dict)
                # If it has operators like $and, assume it's already Chroma format
                chroma_filter = filter
                if filter and not any(k.startswith("$") for k in filter.keys()):
                    # Check if it needs conversion (heuristic)
                    # Keys may be simple fields with simple values; range keys require conversion
                    if any(
                        k in ["min_price", "max_price", "year_built_min"] for k in filter.keys()
                    ):
                        chroma_filter = self._build_chroma_filter(filter)

                with self._vector_lock:
                    results = vector_store.similarity_search_with_score(
                        query=query, k=k, filter=chroma_filter, **kwargs
                    )
                    return results  # type: ignore[no-any-return]
            else:
                raise RuntimeError("no_vector_store")
        except Exception as e:
            # Fallback to simple text search on cached documents
            try:
                q = [t for t in query.lower().split() if t]
                scored: List[tuple[Document, float]] = []
                with self._cache_lock:
                    docs = list(self._documents)

                if not docs:
                    # If we have a vector store but search failed, maybe it's empty or locked?
                    # If we have no docs in memory, we can't do anything.
                    logger.warning("Search failed and no cached docs: %s", sanitize_for_log(e))
                    return []

                # Apply filters manually for fallback
                filtered_docs = docs
                if filter:
                    # Basic manual filtering (simplified)
                    if "city" in filter:
                        filtered_docs = [
                            d for d in filtered_docs if d.metadata.get("city") == filter["city"]
                        ]
                    # ... add more manual filters if needed, but this is fallback

                for d in filtered_docs:
                    txt = d.page_content.lower()
                    s = float(sum(1 for t in q if t in txt))
                    if s > 0:
                        scored.append((d, s))
                scored.sort(key=lambda x: x[1], reverse=True)
                return scored[:k]
            except Exception:
                logger.error("Search error: %s", sanitize_for_log(e))
                return []

    def _build_geo_filter(self, lat: float, lon: float, radius_km: float) -> List[Dict[str, Any]]:
        """
        Build ChromaDB filter for bounding box around a point.
        """
        # 1 deg lat ~ 111.32 km
        lat_delta = radius_km / 111.32
        min_lat = lat - lat_delta
        max_lat = lat + lat_delta

        # 1 deg lon ~ 111.32 * cos(lat) km
        # Clamp lat to -89/89 to avoid division by zero or extreme distortion
        clamped_lat = max(min(lat, 89.0), -89.0)
        lon_delta = radius_km / (111.32 * math.cos(math.radians(clamped_lat)))
        min_lon = lon - lon_delta
        max_lon = lon + lon_delta

        return [
            {"lat": {"$gte": min_lat}},
            {"lat": {"$lte": max_lat}},
            {"lon": {"$gte": min_lon}},
            {"lon": {"$lte": max_lon}},
        ]

    def _build_bbox_filter(
        self,
        min_lat: Optional[float],
        max_lat: Optional[float],
        min_lon: Optional[float],
        max_lon: Optional[float],
    ) -> List[Dict[str, Any]]:
        conditions: List[Dict[str, Any]] = []
        if min_lat is not None:
            conditions.append({"lat": {"$gte": min_lat}})
        if max_lat is not None:
            conditions.append({"lat": {"$lte": max_lat}})
        if min_lon is not None:
            conditions.append({"lon": {"$gte": min_lon}})
        if max_lon is not None:
            conditions.append({"lon": {"$lte": max_lon}})
        return conditions

    def _haversine(self, lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        """Calculate Haversine distance in km."""
        R = 6371  # Earth radius in km
        dlat = math.radians(lat2 - lat1)
        dlon = math.radians(lon2 - lon1)
        a = math.sin(dlat / 2) * math.sin(dlat / 2) + math.cos(math.radians(lat1)) * math.cos(
            math.radians(lat2)
        ) * math.sin(dlon / 2) * math.sin(dlon / 2)
        c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
        return R * c

    def _point_in_polygon(self, lat: float, lon: float, polygon: List[List[float]]) -> bool:
        """
        Check if a point is inside a polygon using ray casting algorithm.

        Args:
            lat: Point latitude
            lon: Point longitude
            polygon: List of [lon, lat] coordinate pairs (GeoJSON format)

        Returns:
            True if point is inside polygon, False otherwise
        """
        if len(polygon) < 3:
            return False

        n = len(polygon)
        inside = False

        j = n - 1
        for i in range(n):
            xi, yi = polygon[i][0], polygon[i][1]  # lon, lat
            xj, yj = polygon[j][0], polygon[j][1]  # lon, lat

            # Ray casting: check if ray from point crosses edge
            if ((yi > lat) != (yj > lat)) and (lon < (xj - xi) * (lat - yi) / (yj - yi) + xi):
                inside = not inside

            j = i

        return inside

    def hybrid_search(
        self,
        query: str,
        filters: Optional[Dict[str, Any]] = None,
        k: int = 5,
        alpha: float = 0.7,
        lat: Optional[float] = None,
        lon: Optional[float] = None,
        radius_km: Optional[float] = None,
        min_lat: Optional[float] = None,
        max_lat: Optional[float] = None,
        min_lon: Optional[float] = None,
        max_lon: Optional[float] = None,
        polygon: Optional[List[List[float]]] = None,
        sort_by: Optional[str] = None,
        sort_order: Optional[str] = "desc",
        ranking_weights: Optional[Any] = None,
    ) -> List[tuple[Document, float]]:
        """
        Perform hybrid search (Vector + Keyword Rescoring) with filters, geo, and sorting.

        Args:
            query: Search query
            filters: Metadata filters
            k: Number of results
            alpha: Weight for vector score (overridden by ranking_weights if provided)
            lat: Latitude for geo-search
            lon: Longitude for geo-search
            radius_km: Radius in km
            polygon: GeoJSON polygon coordinates for polygon-based filtering
            sort_by: Field to sort by (e.g. 'price', 'price_per_sqm')
            sort_order: 'asc' or 'desc'
            ranking_weights: Optional RankingWeights object for runtime configuration.
                            When provided, its alpha value overrides the alpha parameter.

        Returns:
            List of (Document, combined_score) tuples
        """
        # Use alpha from ranking_weights if provided
        if ranking_weights is not None:
            effective_alpha = ranking_weights.alpha
        else:
            effective_alpha = alpha
        # 0. Prepare Filters
        final_filter = filters
        # Convert simple dict to Chroma filter if needed
        if filters and not any(key.startswith("$") for key in filters.keys()):
            final_filter = self._build_chroma_filter(filters)

        # Add Geo Bounding Box
        if lat is not None and lon is not None and radius_km is not None:
            geo_conditions = self._build_geo_filter(lat, lon, radius_km)
            if final_filter:
                if "$and" in final_filter:
                    final_filter["$and"].extend(geo_conditions)
                else:
                    final_filter = {"$and": [final_filter] + geo_conditions}
            else:
                final_filter = {"$and": geo_conditions}

        bbox_conditions = self._build_bbox_filter(min_lat, max_lat, min_lon, max_lon)
        if bbox_conditions:
            if final_filter:
                if "$and" in final_filter:
                    final_filter["$and"].extend(bbox_conditions)
                else:
                    final_filter = {"$and": [final_filter] + bbox_conditions}
            else:
                final_filter = {"$and": bbox_conditions}

        # 1. Get initial results from Vector Store
        # Fetch more if sorting or geo-filtering to allow for post-processing
        fetch_k = k * 5 if (sort_by or radius_km) else k * 3

        # If query is empty, we can't use similarity_search efficiently with relevance.
        # But we rely on 'search' method fallback or behavior.
        # If 'search' handles empty query by returning cached docs or random, we use that.
        vector_results = self.search(query, k=fetch_k, filter=final_filter)

        if not vector_results:
            return []

        # Post-filter for precise Geo Radius (Bounding box is square, we want circle)
        if lat is not None and lon is not None and radius_km is not None:
            filtered_results = []
            for doc, score in vector_results:
                d_lat = doc.metadata.get("lat")
                d_lon = doc.metadata.get("lon")
                if d_lat is not None and d_lon is not None:
                    dist = self._haversine(lat, lon, float(d_lat), float(d_lon))
                    if dist <= radius_km:
                        filtered_results.append((doc, score))
            vector_results = filtered_results

        # Post-filter for polygon-based geo-search
        if polygon is not None and len(polygon) >= 3:
            filtered_results = []
            for doc, score in vector_results:
                d_lat = doc.metadata.get("lat")
                d_lon = doc.metadata.get("lon")
                if d_lat is not None and d_lon is not None:
                    if self._point_in_polygon(float(d_lat), float(d_lon), polygon):
                        filtered_results.append((doc, score))
            vector_results = filtered_results

        if not vector_results:
            return []

        if not query.strip():
            # If no query, we just return results (sorted if needed)
            # Assign dummy score if needed, or keep vector score (which might be meaningless)
            combined_results = vector_results
        else:
            # 2. Rescore with BM25 or Simple Term Overlap
            # ... (BM25 logic) ...
            docs = [doc for doc, _ in vector_results]
            texts = [doc.page_content for doc in docs]
            tokenized_query = query.lower().split()

            bm25_scores = []
            bm25_okapi = runtime.bm25_class()
            if bm25_okapi:
                try:
                    tokenized_corpus = [doc.lower().split() for doc in texts]
                    bm25 = bm25_okapi(tokenized_corpus)
                    bm25_scores = bm25.get_scores(tokenized_query)
                    # Normalize BM25 scores (min-max)
                    if len(bm25_scores) > 0:
                        min_s = min(bm25_scores)
                        max_s = max(bm25_scores)
                        if max_s > min_s:
                            bm25_scores = [(s - min_s) / (max_s - min_s) for s in bm25_scores]
                        else:
                            bm25_scores = [1.0 if max_s > 0 else 0.0 for _ in bm25_scores]
                except Exception as e:
                    logger.warning("BM25 scoring failed: %s", sanitize_for_log(e))
                    bm25_scores = [0.0] * len(docs)
            else:
                # Fallback: Simple Term Frequency
                for text in texts:
                    txt_lower = text.lower()
                    score = sum(1 for term in tokenized_query if term in txt_lower)
                    bm25_scores.append(float(score))
                # Normalize
                max_s = max(bm25_scores) if bm25_scores else 0
                if max_s > 0:
                    bm25_scores = [s / max_s for s in bm25_scores]

            # 3. Combine Scores
            combined_results = []
            for i, (doc, vec_score) in enumerate(vector_results):
                sim_score = 1.0 / (1.0 + vec_score)
                keyword_score = bm25_scores[i] if i < len(bm25_scores) else 0.0
                final_score = (effective_alpha * sim_score) + (
                    (1 - effective_alpha) * keyword_score
                )
                combined_results.append((doc, final_score))

        # 4. Sort and return top K
        if sort_by and sort_by != "relevance":
            reverse = sort_order == "desc"

            def get_sort_val(item: tuple[Document, float]) -> float:
                doc = item[0]
                val = doc.metadata.get(sort_by)
                # Handle None/Missing: put at end
                if val is None:
                    # None values are always placed last
                    return float("-inf") if reverse else float("inf")
                try:
                    return float(val)
                except (TypeError, ValueError):
                    return float("-inf") if reverse else float("inf")

            combined_results.sort(key=get_sort_val, reverse=reverse)
        else:
            combined_results.sort(key=lambda x: x[1], reverse=True)

        return combined_results[:k]

    def search_by_metadata(
        self,
        city: Optional[str] = None,
        min_price: Optional[float] = None,
        max_price: Optional[float] = None,
        min_rooms: Optional[float] = None,
        has_parking: Optional[bool] = None,
        k: int = 5,
    ) -> List[Document]:
        """
        Search properties by metadata filters.

        Args:
            city: Filter by city
            min_price: Minimum price
            max_price: Maximum price
            min_rooms: Minimum number of rooms
            has_parking: Filter by parking availability
            k: Number of results

        Returns:
            List of matching documents
        """
        # If vector store is missing, use fallback cache
        vector_store = self._get_vector_store()
        if vector_store is None:
            with self._cache_lock:
                docs = list(self._documents)
            filtered: List[Document] = []
            for doc in docs:
                md = doc.metadata
                if city and md.get("city") != city:
                    continue
                if has_parking is not None and md.get("has_parking") != has_parking:
                    continue
                raw_price = md.get("price")
                try:
                    price_val = float(raw_price) if raw_price is not None else None
                except (TypeError, ValueError):
                    price_val = None
                if price_val is None:
                    continue
                if min_price is not None and price_val < min_price:
                    continue
                if max_price is not None and price_val > max_price:
                    continue
                raw_rooms = md.get("rooms")
                try:
                    rooms_val = float(raw_rooms) if raw_rooms is not None else None
                except (TypeError, ValueError):
                    rooms_val = None
                if rooms_val is None:
                    continue
                if min_rooms is not None and rooms_val < min_rooms:
                    continue
                filtered.append(doc)
                if len(filtered) >= k:
                    break
            return filtered

        filter_dict: Dict[str, Any] = {}

        if city:
            filter_dict["city"] = city

        if has_parking is not None:
            filter_dict["has_parking"] = has_parking

        # Note: ChromaDB has limited support for range queries
        # For complex filtering, retrieve more results and filter in Python
        with self._vector_lock:
            results = vector_store.similarity_search(
                query="",  # Empty query for metadata-only search
                k=k * 5,  # Retrieve more for filtering
                filter=filter_dict if filter_dict else None,
            )

        # Apply additional filters
        filtered = []
        for doc in results:
            metadata = doc.metadata

            # Price filters
            if min_price is not None and metadata.get("price", 0) < min_price:
                continue
            if max_price is not None and metadata.get("price", float("inf")) > max_price:
                continue

            # Rooms filter
            if min_rooms is not None and metadata.get("rooms", 0) < min_rooms:
                continue

            filtered.append(doc)

            if len(filtered) >= k:
                break

        return filtered

    def get_retriever(
        self, search_type: str = "mmr", k: int = 5, fetch_k: int = 20, **kwargs: Any
    ) -> BaseRetriever:
        """
        Get a LangChain retriever for this vector store.

        Args:
            search_type: Type of search ('similarity', 'mmr', 'similarity_score_threshold')
            k: Number of documents to return
            fetch_k: Number of documents to fetch for MMR
            **kwargs: Additional retriever parameters

        Returns:
            LangChain retriever instance
        """
        stats = self.get_stats()
        # Use DB retriever only if we actually have documents in the DB
        db_count = stats.get("db_document_count", 0)

        vector_store = self._get_vector_store()
        if vector_store is not None and db_count > 0:
            return vector_store.as_retriever(  # type: ignore[no-any-return]
                search_type=search_type, search_kwargs={"k": k, "fetch_k": fetch_k, **kwargs}
            )
        else:

            class FallbackRetriever(BaseRetriever):
                docs: List[Document]
                kk: int

                class Config:
                    arbitrary_types_allowed = True

                def _get_relevant_documents(
                    self,
                    query: str,
                    *,
                    run_manager: Optional[CallbackManagerForRetrieverRun] = None,
                ) -> List[Document]:
                    q = [t for t in query.lower().split() if t]
                    scored: List[tuple[Document, float]] = []
                    for d in self.docs:
                        txt = d.page_content.lower()
                        s = float(sum(1 for t in q if t in txt))
                        if s > 0:
                            scored.append((d, s))
                    scored.sort(key=lambda x: x[1], reverse=True)
                    return [d for d, _s in scored[: self.kk]]

            with self._cache_lock:
                docs = list(self._documents)
            return FallbackRetriever(docs=docs, kk=k)
