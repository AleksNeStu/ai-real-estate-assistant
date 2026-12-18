"""The listing generator: description, headlines and social posts for a property."""

import asyncio
import logging
from typing import Annotated, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field

from api.dependencies import (
    get_optional_llm,
    get_vector_store,
)
from api.deps.auth import get_proven_user_email
from core.security_utils import sanitize_for_log
from tools.listing_generator_tools import (
    HeadlineGeneratorTool,
    PropertyDescriptionGeneratorTool,
    SocialMediaContentGeneratorTool,
)
from tools.llm_resolution import resolve_tool_llm
from utils.free_tier import llm_spend_guard
from vector_store.chroma_store import ChromaPropertyStore

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Tools"])


# ============================================================================
# Task #54: Listing Generation
# ============================================================================

# Tone options supported by the tools
LISTING_TONES = ["professional", "friendly", "luxury", "engaging"]
# Languages supported by the tools
LISTING_LANGUAGES = ["en", "pl", "es", "de", "fr", "it", "pt", "ru"]
# Headline styles
HEADLINE_STYLES = ["catchy", "professional", "seo"]
# Social media platforms
SOCIAL_PLATFORMS = ["facebook", "instagram", "linkedin", "twitter"]


class ListingGenerationRequest(BaseModel):
    """Request for generating property listing content."""

    property_id: str
    tone: str = "professional"
    language: str = "en"
    generate_description: bool = True
    generate_headlines: bool = True
    headline_count: int = Field(default=5, ge=1, le=10)
    headline_style: str = "catchy"
    generate_social: bool = True
    social_platform: str = "facebook"


class ListingGenerationResponse(BaseModel):
    """Response with generated listing content."""

    description: Optional[str] = None
    headlines: Optional[List[str]] = None
    social_content: Optional[str] = None
    char_counts: dict[str, int] = {}
    error: Optional[str] = None


@router.post(
    "/tools/generate-listing",
    response_model=ListingGenerationResponse,
    tags=["Tools"],
    # Description, headlines and social post: three model calls per request.
    dependencies=[Depends(llm_spend_guard(cost=3))],
)
async def generate_listing(
    request: ListingGenerationRequest,
    http_request: Request,
    store: Annotated[Optional[ChromaPropertyStore], Depends(get_vector_store)],
    proven_email: Annotated[Optional[str], Depends(get_proven_user_email)] = None,
):
    """
    Generate AI-powered listing content for a property.

    Generates:
    - Property description with customizable tone and language
    - Multiple headline variants
    - Platform-specific social media content

    All generated content respects platform character limits.
    """
    if not store:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Vector store unavailable",
        )

    # Validate inputs
    if request.tone not in LISTING_TONES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid tone. Supported: {', '.join(LISTING_TONES)}",
        )
    if request.language not in LISTING_LANGUAGES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(f"Invalid language. Supported: {', '.join(LISTING_LANGUAGES)}"),
        )
    if request.headline_style not in HEADLINE_STYLES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(f"Invalid headline style. Supported: {', '.join(HEADLINE_STYLES)}"),
        )
    if request.social_platform not in SOCIAL_PLATFORMS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(f"Invalid social platform. Supported: {', '.join(SOCIAL_PLATFORMS)}"),
        )

    property_id = request.property_id.strip()
    if not property_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="property_id is required",
        )

    # Fetch property from vector store
    docs = await asyncio.to_thread(store.get_properties_by_ids, [property_id])
    if not docs:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Property not found",
        )

    # Convert property to text for the tools
    md = docs[0].metadata or {}

    # Build property data string
    property_parts = []
    if md.get("city"):
        loc = f"{md.get('city')}, {md.get('country', '')}"
        property_parts.append(f"Location: {loc}")
    if md.get("property_type"):
        property_parts.append(f"Type: {md.get('property_type')}")
    if md.get("rooms"):
        property_parts.append(f"Rooms: {md.get('rooms')}")
    if md.get("bathrooms"):
        property_parts.append(f"Bathrooms: {md.get('bathrooms')}")
    if md.get("area_sqm"):
        property_parts.append(f"Area: {md.get('area_sqm')} sqm")
    if md.get("price"):
        price_str = f"{md.get('price')} {md.get('currency', 'EUR')}"
        property_parts.append(f"Price: {price_str}")
    if md.get("year_built"):
        property_parts.append(f"Year built: {md.get('year_built')}")

    # Add amenities
    amenities = []
    if md.get("has_parking"):
        amenities.append("parking")
    if md.get("has_garden"):
        amenities.append("garden")
    if md.get("has_balcony"):
        amenities.append("balcony")
    if md.get("has_elevator"):
        amenities.append("elevator")
    if md.get("has_pool"):
        amenities.append("pool")
    if md.get("is_furnished"):
        amenities.append("furnished")
    if amenities:
        property_parts.append(f"Amenities: {', '.join(amenities)}")

    # Add existing description if available
    if md.get("description"):
        property_parts.append(f"Description: {md.get('description')}")

    property_data = "\n".join(property_parts)

    # The model is resolved here and not through a dependency: a request
    # with a wrong tone has to be answered with 400 even on a deployment
    # that holds no provider key at all. The dependency raised before the
    # handler ever ran, so the endpoint answered 500 for a mistake in the
    # request - and the tests of the endpoint needed a key to run.
    llm = await get_optional_llm(proven_email=proven_email, request=http_request)
    if llm is None:
        # The tools resolve the model themselves when they get none: the
        # mock model of a demo deployment, the configured provider
        # otherwise.
        llm = resolve_tool_llm(task_type="generate listing")

    # Initialize tools
    description_tool = PropertyDescriptionGeneratorTool(llm=llm)
    headline_tool = HeadlineGeneratorTool(llm=llm)
    social_tool = SocialMediaContentGeneratorTool(llm=llm)

    # Generate content
    description = None
    headlines = None
    social_content = None
    char_counts: dict[str, int] = {}
    error = None

    try:
        if request.generate_description:
            description = description_tool._run(
                property_data=property_data,
                tone=request.tone,
                language=request.language,
                max_words=150,
            )
            if not description.startswith("Error:"):
                char_counts["description"] = len(description)
            else:
                error = description
                description = None

        if request.generate_headlines and not error:
            headline_result = headline_tool._run(
                property_data=property_data,
                count=request.headline_count,
                style=request.headline_style,
                language=request.language,
            )
            if not headline_result.startswith("Error:"):
                # Parse headlines from result
                headlines = [
                    line.split(" [")[0].strip()
                    for line in headline_result.split("\n")
                    if line.strip() and not line.startswith("Error:")
                ]
                hl_len = sum(len(h) for h in headlines) if headlines else 0
                char_counts["headlines"] = hl_len
            else:
                if not error:
                    error = headline_result

        if request.generate_social and not error:
            social_content = social_tool._run(
                property_data=property_data,
                platform=request.social_platform,
                tone=request.tone,
                language=request.language,
                include_emojis=True,
                include_call_to_action=True,
            )
            if not social_content.startswith("Error:"):
                # Remove the header line
                if social_content.startswith("=== "):
                    lines = social_content.split("\n")[1:]
                    social_content = "\n".join(lines).strip()
                if social_content:
                    char_counts["social"] = len(social_content)
            else:
                if not error:
                    error = social_content

    except Exception as e:
        logger.error("Listing generation failed: %s", sanitize_for_log(e))
        error = "Generation failed. Please try again."

    return ListingGenerationResponse(
        description=description,
        headlines=headlines,
        social_content=social_content,
        char_counts=char_counts,
        error=error,
    )


# ============================================================================
# Task #115: Negotiation Helper
# ============================================================================
