"""The router of the lead endpoints and the limits its public routes carry.

Every part of this package registers its routes on the one router below, so
the OpenAPI document and the route matching are the ones the endpoints had
when they lived in a single module.
"""

from fastapi import APIRouter

from api.middleware.rate_limit import per_ip_route_limit

router = APIRouter(prefix="/leads", tags=["Lead Scoring"])

# The visitor forms (the waitlist, the footer, a lead) write a row each and
# take no account: five per minute per address.
_VISITOR_LIMIT = per_ip_route_limit(5, "lead-visitor")
_LEAD_LIMIT = per_ip_route_limit(5, "lead-create")
