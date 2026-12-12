"""The logger the neighborhood quality tools write through.

The logger name is fixed so that a record keeps the name it had when the
tools were a single module.
"""

import logging

logger = logging.getLogger("tools.neighborhood_tools")
