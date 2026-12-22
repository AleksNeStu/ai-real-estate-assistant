"""The finance calculators: mortgage, total cost of ownership, investment, portfolio, rent vs buy."""

import asyncio
import logging

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel

from core.security_utils import sanitize_for_log
from data.location_defaults import get_available_locations, get_location_defaults
from tools.portfolio_tools import (
    PortfolioAnalysisInput,
    PortfolioAnalysisResult,
    PortfolioAnalyzerTool,
)
from tools.property_tools import (
    AdvancedInvestmentInput,
    AdvancedInvestmentResult,
    AdvancedInvestmentTool,
    InvestmentAnalysisInput,
    InvestmentAnalysisResult,
    InvestmentCalculatorTool,
    MortgageCalculatorTool,
    MortgageInput,
    MortgageResult,
    RentVsBuyCalculatorTool,
    RentVsBuyInput,
    RentVsBuyResult,
    TCOCalculatorTool,
    TCOComparisonInput,
    TCOComparisonResult,
    TCOComparisonTool,
    TCOInput,
    TCOResult,
)

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Tools"])


@router.post("/tools/mortgage-calculator", response_model=MortgageResult, tags=["Tools"])
async def calculate_mortgage(input_data: MortgageInput):
    """
    Calculate mortgage payments.
    """
    try:
        # May read the NBP reference rate over the network: off the event loop.
        return await asyncio.to_thread(
            MortgageCalculatorTool.calculate,
            property_price=input_data.property_price,
            down_payment_percent=input_data.down_payment_percent,
            interest_rate=input_data.interest_rate,
            loan_years=input_data.loan_years,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e
    except Exception as e:
        # The exception text stays in the log; the caller gets a sentence.
        logger.error("Calculation failed: %s", sanitize_for_log(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Calculation failed. Please try again.",
        ) from e


@router.post("/tools/tco-calculator", response_model=TCOResult, tags=["Tools"])
async def calculate_tco(input_data: TCOInput):
    """
    Calculate Total Cost of Ownership for a property.
    Includes mortgage, property taxes, insurance, HOA fees, utilities, maintenance, and parking.
    """
    try:
        # May read the NBP reference rate over the network: off the event loop.
        return await asyncio.to_thread(
            TCOCalculatorTool.calculate,
            property_price=input_data.property_price,
            down_payment_percent=input_data.down_payment_percent,
            interest_rate=input_data.interest_rate,
            loan_years=input_data.loan_years,
            monthly_hoa=input_data.monthly_hoa,
            annual_property_tax=input_data.annual_property_tax,
            annual_insurance=input_data.annual_insurance,
            monthly_utilities=input_data.monthly_utilities,
            monthly_internet=input_data.monthly_internet,
            monthly_parking=input_data.monthly_parking,
            maintenance_percent=input_data.maintenance_percent,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e
    except Exception as e:
        # The exception text stays in the log; the caller gets a sentence.
        logger.error("Calculation failed: %s", sanitize_for_log(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Calculation failed. Please try again.",
        ) from e


# Task #52: TCO Comparison Endpoint
@router.post("/tools/tco-comparison", response_model=TCOComparisonResult, tags=["Tools"])
async def compare_tco(input_data: TCOComparisonInput):
    """
    Compare Total Cost of Ownership between two property scenarios.

    Provides:
    - Side-by-side enhanced TCO analysis with projections
    - Cost difference calculations (monthly and total)
    - Break-even analysis (when one scenario becomes better)
    - Trade-off analysis with pros/cons
    - Priority-weighted recommendation based on user preferences
    """
    try:
        # May read the NBP reference rate over the network: off the event loop.
        return await asyncio.to_thread(
            TCOComparisonTool.calculate,
            input_data.scenario_a,
            input_data.scenario_b,
            scenario_a_name=input_data.scenario_a_name,
            scenario_b_name=input_data.scenario_b_name,
            comparison_years=input_data.comparison_years,
            appreciation_rate=input_data.appreciation_rate,
            priority_monthly_cashflow=input_data.priority_monthly_cashflow,
            priority_long_term_equity=input_data.priority_long_term_equity,
            priority_total_cost=input_data.priority_total_cost,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e
    except Exception as e:
        # The exception text stays in the log; the caller gets a sentence.
        logger.error("Comparison failed: %s", sanitize_for_log(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Comparison failed. Please try again.",
        ) from e


# Task #52: Location Defaults Endpoint
class LocationDefaultsResponse(BaseModel):
    """Response model for location defaults."""

    country: str
    region: str
    property_tax_rate: float
    avg_insurance_rate: float
    avg_utilities_per_sqm: float
    avg_internet: float
    avg_parking: float
    currency: str = "USD"


class AvailableLocationsResponse(BaseModel):
    """Response model for available locations."""

    locations: dict[str, list[str]]


@router.get(
    "/tools/tco-location-defaults",
    response_model=LocationDefaultsResponse,
    tags=["Tools"],
)
async def get_tco_location_defaults(country: str, region: str | None = None):
    """
    Get location-based default cost estimates for TCO Calculator.

    Returns reasonable default values for:
    - Property tax rates (annual % of property value)
    - Insurance rates (annual % of property value)
    - Utilities per sqm (monthly)
    - Internet costs (monthly)
    - Parking costs (monthly)

    Supports EU (DE, ES, GB, FR, IT, NL) and USA regions.
    """
    try:
        defaults = get_location_defaults(country, region)
        return LocationDefaultsResponse(
            country=country.upper(),
            region=region.lower().replace(" ", "_").replace("-", "_") if region else "default",
            property_tax_rate=defaults["property_tax_rate"],
            avg_insurance_rate=defaults["avg_insurance_rate"],
            avg_utilities_per_sqm=defaults["avg_utilities_per_sqm"],
            avg_internet=defaults["avg_internet"],
            avg_parking=defaults["avg_parking"],
            currency=defaults.get("currency", "USD"),
        )
    except Exception as e:
        # The exception text stays in the log; the caller gets a sentence.
        logger.error("Failed to get location defaults: %s", sanitize_for_log(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get location defaults. Please try again.",
        ) from e


@router.get(
    "/tools/tco-available-locations",
    response_model=AvailableLocationsResponse,
    tags=["Tools"],
)
async def list_tco_available_locations():
    """
    List all available locations with TCO default values.

    Returns a dictionary mapping country codes to lists of available regions.
    """
    try:
        return AvailableLocationsResponse(locations=get_available_locations())
    except Exception as e:
        # The exception text stays in the log; the caller gets a sentence.
        logger.error("Failed to get available locations: %s", sanitize_for_log(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get available locations. Please try again.",
        ) from e


@router.post("/tools/investment-analysis", response_model=InvestmentAnalysisResult, tags=["Tools"])
async def calculate_investment_analysis(input_data: InvestmentAnalysisInput):
    """
    Calculate investment property metrics including ROI, cap rate, cash flow, and rental yield.
    """
    try:
        return InvestmentCalculatorTool.calculate(
            property_price=input_data.property_price,
            monthly_rent=input_data.monthly_rent,
            down_payment_percent=input_data.down_payment_percent,
            closing_costs=input_data.closing_costs,
            renovation_costs=input_data.renovation_costs,
            interest_rate=input_data.interest_rate,
            loan_years=input_data.loan_years,
            property_tax_monthly=input_data.property_tax_monthly,
            insurance_monthly=input_data.insurance_monthly,
            hoa_monthly=input_data.hoa_monthly,
            maintenance_percent=input_data.maintenance_percent,
            vacancy_rate=input_data.vacancy_rate,
            management_percent=input_data.management_percent,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e
    except Exception as e:
        # The exception text stays in the log; the caller gets a sentence.
        logger.error("Calculation failed: %s", sanitize_for_log(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Calculation failed. Please try again.",
        ) from e


# Task #39: Advanced Investment Analytics
@router.post(
    "/tools/advanced-investment-analysis",
    response_model=AdvancedInvestmentResult,
    tags=["Tools"],
)
async def calculate_advanced_investment(input_data: AdvancedInvestmentInput):
    """
    Advanced investment analysis with multi-year projections, tax implications,
    appreciation scenarios, and risk assessment.
    """
    try:
        return AdvancedInvestmentTool.calculate(
            property_price=input_data.property_price,
            monthly_rent=input_data.monthly_rent,
            down_payment_percent=input_data.down_payment_percent,
            interest_rate=input_data.interest_rate,
            loan_years=input_data.loan_years,
            property_tax_monthly=input_data.property_tax_monthly,
            insurance_monthly=input_data.insurance_monthly,
            hoa_monthly=input_data.hoa_monthly,
            maintenance_percent=input_data.maintenance_percent,
            vacancy_rate=input_data.vacancy_rate,
            management_percent=input_data.management_percent,
            projection_years=input_data.projection_years,
            appreciation_rate=input_data.appreciation_rate,
            rent_growth_rate=input_data.rent_growth_rate,
            marginal_tax_rate=input_data.marginal_tax_rate,
            land_value_ratio=input_data.land_value_ratio,
            market_volatility=input_data.market_volatility,
            closing_costs=input_data.closing_costs,
            renovation_costs=input_data.renovation_costs,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e
    except Exception as e:
        # The exception text stays in the log; the caller gets a sentence.
        logger.error("Advanced analysis failed: %s", sanitize_for_log(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Advanced analysis failed. Please try again.",
        ) from e


# Task #39: Portfolio Analysis
@router.post(
    "/tools/portfolio-analysis",
    response_model=PortfolioAnalysisResult,
    tags=["Tools"],
)
async def analyze_portfolio(input_data: PortfolioAnalysisInput):
    """
    Analyze a portfolio of investment properties including aggregate metrics,
    diversification scores, and risk assessment.
    """
    try:
        return PortfolioAnalyzerTool.calculate(
            properties=input_data.properties,
            market_volatility_by_city=input_data.market_volatility_by_city,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e
    except Exception as e:
        # The exception text stays in the log; the caller gets a sentence.
        logger.error("Portfolio analysis failed: %s", sanitize_for_log(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Portfolio analysis failed. Please try again.",
        ) from e


# Task #42: Rent vs Buy Calculator
@router.post(
    "/tools/rent-vs-buy",
    response_model=RentVsBuyResult,
    tags=["Tools"],
)
async def calculate_rent_vs_buy(input_data: RentVsBuyInput):
    """
    Compare renting vs buying a property over time.

    Calculates:
    - Monthly payment comparison
    - Total cost over time
    - Break-even point (when buying becomes cheaper)
    - Opportunity cost of down payment
    - Tax benefits of ownership
    - Property appreciation impact
    """
    try:
        return RentVsBuyCalculatorTool.calculate(
            property_price=input_data.property_price,
            monthly_rent=input_data.monthly_rent,
            down_payment_percent=input_data.down_payment_percent,
            interest_rate=input_data.interest_rate,
            loan_years=input_data.loan_years,
            annual_property_tax=input_data.annual_property_tax,
            annual_insurance=input_data.annual_insurance,
            monthly_hoa=input_data.monthly_hoa,
            maintenance_percent=input_data.maintenance_percent,
            appreciation_rate=input_data.appreciation_rate,
            rent_increase_rate=input_data.rent_increase_rate,
            investment_return_rate=input_data.investment_return_rate,
            marginal_tax_rate=input_data.marginal_tax_rate,
            projection_years=input_data.projection_years,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e
    except Exception as e:
        # The exception text stays in the log; the caller gets a sentence.
        logger.error("Rent vs Buy calculation failed: %s", sanitize_for_log(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Rent vs Buy calculation failed. Please try again.",
        ) from e
