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
                description="Estimate a price from the sales of the register or comparable listings.",
            ),
            ToolInfo(
                name="crm_sync_contact",
                description="Send a contact to the CRM behind CRM_WEBHOOK_URL.",
            ),
        ]
    )
    return items
