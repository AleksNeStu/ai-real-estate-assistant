"""The catalogue of the tools: GET /tools."""

import logging
from typing import List

from fastapi import APIRouter
from pydantic import BaseModel

from tools.property_tools import (
    create_property_tools,
)

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Tools"])


class ToolInfo(BaseModel):
    """Information about an available tool."""

    name: str
    description: str


@router.get("/tools", response_model=List[ToolInfo], tags=["Tools"])
async def list_tools():
    """List available tools."""
    tools = create_property_tools()
    items = [ToolInfo(name=tool.name, description=tool.description) for tool in tools]
    items.extend(
        [
            ToolInfo(
                name="valuation",
                description="Estimate property value from listing metadata (CE stub; may be disabled).",
            ),
            ToolInfo(
                name="legal_check",
                description="Basic contract text risk check (CE stub; may be disabled).",
            ),
            ToolInfo(
                name="enrich_address",
                description="Address enrichment (CE stub; gated by DATA_ENRICHMENT_ENABLED).",
            ),
            ToolInfo(
                name="crm_sync_contact",
                description="CRM contact sync via webhook (CE stub; gated by CRM_WEBHOOK_URL).",
            ),
        ]
    )
    return items
