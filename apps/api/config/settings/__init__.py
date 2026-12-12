"""
Application settings and configuration.

This module provides centralized configuration management for the application.
"""

import os

from ._helpers import _dedupe_preserve_order, _demo_env_flag, _parse_csv_list
from .models import AppSettings, get_settings, update_api_key

# Global settings instance
settings = AppSettings()

__all__ = [
    "AppSettings",
    "settings",
    "get_settings",
    "update_api_key",
    "_parse_csv_list",
    "_dedupe_preserve_order",
    "_demo_env_flag",
    "os",
]
