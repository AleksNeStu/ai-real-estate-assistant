"""The router of the data source endpoints.

Every part of this package registers its routes on the one router below, so
the OpenAPI document and the route matching are the ones the endpoints had
when they lived in a single module.
"""

from fastapi import APIRouter

router = APIRouter(prefix="/data-sources", tags=["Data Sources"])
