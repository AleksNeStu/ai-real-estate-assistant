"""
Total Cost of Ownership (TCO) and Rent vs Buy calculation tools.

Provides TCO calculator, TCO comparison between two scenarios,
and rent vs buy decision analysis.

The interest rate of the TCO calculator is read from the NBP reference rate
when the caller does not supply one, and every answer names the rate it used
and the date that rate was published.
"""

from .calculator import (
    EnhancedTCOResult,
    TCOCalculatorTool,
    TCOInput,
    TCOLocationDefaults,
    TCOProjection,
    TCOResult,
)
from .comparison import TCOComparisonInput, TCOComparisonResult, TCOComparisonTool
from .rent_vs_buy import RentVsBuyCalculatorTool, RentVsBuyInput, RentVsBuyResult, YearlyBreakdown

__all__ = [
    "EnhancedTCOResult",
    "RentVsBuyCalculatorTool",
    "RentVsBuyInput",
    "RentVsBuyResult",
    "TCOCalculatorTool",
    "TCOComparisonInput",
    "TCOComparisonResult",
    "TCOComparisonTool",
    "TCOInput",
    "TCOLocationDefaults",
    "TCOProjection",
    "TCOResult",
    "YearlyBreakdown",
]
