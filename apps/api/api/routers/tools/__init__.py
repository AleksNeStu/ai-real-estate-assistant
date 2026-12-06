"""The tool endpoints under /api/v1/tools, one router assembled from the parts.

The parts are registered in the order the endpoints were declared when they
lived in a single module, so the OpenAPI document and the route matching are
unchanged. A test that replaces a name an endpoint looks up patches the part
that looks it up, e.g. ``api.routers.tools.listing.HeadlineGeneratorTool``.
"""

from fastapi import APIRouter

from api.routers.tools import analysis, catalogue, commute, finance, listing, negotiation
from api.routers.tools._shared import _to_float, _to_int

router = APIRouter()
for _part in (catalogue, finance, analysis, commute, listing, negotiation):
    router.include_router(_part.router)

__all__ = [
    "router",
    "analysis",
    "catalogue",
    "commute",
    "finance",
    "listing",
    "negotiation",
    "_to_float",
    "_to_int",
]
