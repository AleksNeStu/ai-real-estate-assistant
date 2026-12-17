"""The vocabulary of the API contract comparison."""

from __future__ import annotations

# The version of the API contract the baseline describes. The versioning
# middleware announces the same number on every /api/ response.
CONTRACT_VERSION = "1.0.0"

BREAKING = "breaking"
COMPATIBLE = "compatible"

# Where a schema sits in the conversation. A request is what a consumer
# sends, a response is what it reads. The two break in different ways, so
# the comparison needs to know which side it is on.
CONTEXT_REQUEST = "request"
CONTEXT_RESPONSE = "response"
CONTEXT_UNKNOWN = "unknown"

# How deep the comparison walks into nested schemas. A schema that points at
# itself would otherwise walk forever.
MAX_DEPTH = 25
