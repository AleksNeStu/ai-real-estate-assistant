"""The logger the personalization service writes through.

The logger name is fixed so that a record keeps the name it had when the
service was a single module.
"""

import logging

logger = logging.getLogger("services.personalization_service")
