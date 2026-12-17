"""Search, chat and RAG request/response models."""

from enum import Enum
from typing import Annotated, Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field

from data.schemas import Property


class SortOrder(str, Enum):
    ASC = "asc"
    DESC = "desc"


class SortField(str, Enum):
    RELEVANCE = "relevance"
    PRICE = "price"
    PRICE_PER_SQM = "price_per_sqm"
    AREA = "area_sqm"
    YEAR_BUILT = "year_built"


class ScoreComponent(BaseModel):
    """A single component of the final ranking score."""

    name: str = Field(..., description="Component name (e.g., 'semantic_similarity')")
    value: float = Field(..., description="Raw value before weighting")
    weight: float = Field(..., description="Applied weight/boost factor")
    contribution: float = Field(..., description="value * weight")
    description: str = Field(..., description="Human-readable explanation")


class RankingExplanation(BaseModel):
    """Complete ranking explanation for a single property."""

    property_id: str
    final_score: float
    rank: int

    # Core scores
    semantic_score: float = Field(..., description="Vector similarity score (0-1)")
    keyword_score: float = Field(..., description="BM25 keyword score (0-1)")
    hybrid_score: float = Field(..., description="Combined hybrid score")

    # Boost components
    exact_match_boost: float = Field(0.0, description="Boost for exact keyword matches")
    metadata_match_boost: float = Field(0.0, description="Boost for matching user criteria")
    quality_boost: float = Field(0.0, description="Boost for data completeness")
    personalization_boost: float = Field(0.0, description="Boost from user preferences")

    # Penalty components
    diversity_penalty: float = Field(1.0, description="Penalty factor (1.0 = no penalty)")

    # All components as list for detailed breakdown
    components: List[ScoreComponent] = Field(default_factory=list)


class SearchRequest(BaseModel):
    """Search request model."""

    query: str
    limit: int = Field(10, ge=1, le=100)
    filters: Optional[Dict[str, Any]] = None
    alpha: float = 0.7

    # Geospatial
    lat: Optional[float] = Field(None, ge=-90, le=90, description="Latitude for geo-search")
    lon: Optional[float] = Field(None, ge=-180, le=180, description="Longitude for geo-search")
    radius_km: Optional[float] = Field(None, gt=0, description="Radius in kilometers")
    min_lat: Optional[float] = Field(None, ge=-90, le=90, description="Bounding box min latitude")
    max_lat: Optional[float] = Field(None, ge=-90, le=90, description="Bounding box max latitude")
    min_lon: Optional[float] = Field(
        None, ge=-180, le=180, description="Bounding box min longitude"
    )
    max_lon: Optional[float] = Field(
        None, ge=-180, le=180, description="Bounding box max longitude"
    )

    # Polygon filter for drawn areas (GeoJSON polygon coordinates)
    # Each vertex is exactly one [lon, lat] pair: a vertex with one number
    # used to reach the area formula and answer 500.
    polygon: Optional[List[Annotated[List[float], Field(min_length=2, max_length=2)]]] = Field(
        None,
        description="GeoJSON polygon coordinates for geo-search (list of [lon, lat] pairs)",
    )

    # Sorting
    sort_by: Optional[SortField] = SortField.RELEVANCE
    sort_order: Optional[SortOrder] = SortOrder.DESC

    # Ranking explanation (Task #76)
    include_explanation: bool = Field(
        default=False, description="Include ranking explanation in response"
    )


class SearchResultItem(BaseModel):
    """Search result item with score."""

    property: Property
    score: float
    explanation: Optional[RankingExplanation] = Field(
        None, description="Ranking explanation (when include_explanation=True)"
    )


class SearchParsed(BaseModel):
    """What the server read out of the query and applied to the search."""

    city: Optional[str] = Field(None, description="The catalogue city the search was limited to")
    unmatched_location: Optional[str] = Field(
        None, description="A place the query names that the catalogue does not hold"
    )
    min_price: Optional[float] = None
    max_price: Optional[float] = None
    rooms: Optional[float] = None
    property_type: Optional[str] = None
    listing_type: Optional[Literal["sale", "rent"]] = None


class SearchResponse(BaseModel):
    """Search response model."""

    results: List[SearchResultItem]
    count: int
    parsed: SearchParsed = Field(
        default_factory=SearchParsed, description="What the server applied to the search"
    )


class ChatRequest(BaseModel):
    """Chat request model."""

    message: str
    session_id: Optional[str] = None
    stream: bool = False
    include_intermediate_steps: bool = False
    provider: Optional[str] = Field(
        None,
        max_length=32,
        pattern=r"^[a-z0-9-]+$",
        description=(
            "An anonymous visitor's choice of provider: one id of the deployment's "
            "free-tier choices (GET /capabilities, llm.choices). It answers first; "
            "the rest of the cascade still follows."
        ),
    )


class ChatResponse(BaseModel):
    """Chat response model."""

    response: str
    sources: List[Dict[str, Any]] = []
    sources_truncated: bool = False
    citation_stats: Optional["CitationStats"] = Field(None, description="Citation statistics")
    session_id: Optional[str] = None
    intermediate_steps: Optional[List[Dict[str, Any]]] = None
    provider: Optional[str] = Field(
        None, description="The free-tier provider that answered, when the cascade answered."
    )


class RagCitation(BaseModel):
    source: Optional[str] = None
    chunk_index: Optional[int] = None
    page_number: Optional[int] = None
    paragraph_number: Optional[int] = None


class SourceType(str, Enum):
    """Type of citation source."""

    PDF = "pdf"
    DOCX = "docx"
    WEB = "web"
    DATABASE = "database"
    API = "api"
    UNKNOWN = "unknown"


class CitationConfidence(str, Enum):
    """Confidence level for citation relevance."""

    HIGH = "high"  # Direct quote match
    MEDIUM = "medium"  # Semantic match
    LOW = "low"  # Partial match


class EnhancedCitation(BaseModel):
    """Enhanced citation with confidence scoring and validation."""

    # Existing fields (backward compatible)
    source: Optional[str] = None
    chunk_index: Optional[int] = None
    page_number: Optional[int] = None
    paragraph_number: Optional[int] = None

    # New fields for enhanced citations
    source_type: SourceType = SourceType.UNKNOWN
    confidence: CitationConfidence = CitationConfidence.MEDIUM
    confidence_score: float = Field(
        default=0.0, ge=0.0, le=1.0, description="Confidence score 0.0-1.0"
    )
    content_snippet: Optional[str] = Field(None, description="Relevant excerpt from source")
    source_url: Optional[str] = Field(None, description="URL for web sources")
    source_title: Optional[str] = Field(None, description="Human-readable title")
    citation_hash: Optional[str] = Field(None, description="Hash for deduplication")
    is_duplicate: bool = Field(default=False, description="Whether this is a duplicate citation")
    validated: bool = Field(
        default=False, description="Whether citation was validated against source"
    )

    def to_legacy_citation(self) -> RagCitation:
        """Convert to legacy RagCitation for backward compatibility."""
        return RagCitation(
            source=self.source,
            chunk_index=self.chunk_index,
            page_number=self.page_number,
            paragraph_number=self.paragraph_number,
        )


class CitationStats(BaseModel):
    """Statistics about citations in a response."""

    total: int = Field(..., ge=0, description="Total number of citations")
    unique: int = Field(..., ge=0, description="Number of unique citations")
    duplicates: int = Field(..., ge=0, description="Number of duplicate citations")
    by_type: Dict[str, int] = Field(default_factory=dict, description="Count by source type")
    avg_confidence: float = Field(..., ge=0.0, le=1.0, description="Average confidence score")


class RagQaRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=4000)
    top_k: int = Field(5, ge=1, le=50)
    provider: Optional[str] = None
    model: Optional[str] = None
    citation_format: str = Field(
        default="inline", description="Citation format style: inline, footnote, or endnote"
    )
    stream: bool = Field(default=False, description="Enable SSE streaming of response chunks")


class RagQaResponse(BaseModel):
    answer: str
    citations: List[EnhancedCitation] = Field(default_factory=list)
    citation_format: str = Field(default="inline", description="Citation format style used")
    citation_stats: Optional[CitationStats] = Field(None, description="Citation statistics")
    llm_used: bool = False
    provider: Optional[str] = None
    model: Optional[str] = None


class RagResetResponse(BaseModel):
    message: str
    documents_removed: int
    documents_remaining: int


# SSE Event Models for TASK-003.1
class SSEContentEvent(BaseModel):
    """SSE content chunk event."""

    content: str


class SSEErrorEvent(BaseModel):
    """SSE error event for streaming failures."""

    error: str
    request_id: Optional[str] = None


class SSEMetaEvent(BaseModel):
    """SSE meta event with sources and session info."""

    sources: List[Dict[str, Any]] = Field(default_factory=list)
    sources_truncated: bool = False
    session_id: str
    request_id: Optional[str] = None
    intermediate_steps: Optional[List[Dict[str, Any]]] = None
