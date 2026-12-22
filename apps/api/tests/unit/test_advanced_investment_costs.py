"""The advanced calculator counts what the buyer pays on the day of the purchase."""

from tools.investment_tools import AdvancedInvestmentInput, AdvancedInvestmentTool

BASE = {"property_price": 200_000, "monthly_rent": 2_500, "projection_years": 10}


def _result(**costs):
    return AdvancedInvestmentTool.calculate(**{**BASE, **costs})


def test_the_request_accepts_the_costs_the_form_asks_for():
    request = AdvancedInvestmentInput(**BASE, closing_costs=5_000, renovation_costs=15_000)

    assert (request.closing_costs, request.renovation_costs) == (5_000, 15_000)


def test_costs_raise_the_investment_and_lower_the_return():
    without, with_costs = _result(), _result(closing_costs=5_000, renovation_costs=15_000)

    assert with_costs.total_investment - without.total_investment == 20_000
    assert with_costs.cash_on_cash_roi < without.cash_on_cash_roi
    assert with_costs.irr < without.irr


def test_the_advanced_result_carries_the_standard_figures_its_report_prints():
    result = _result()

    assert result.gross_yield > 0
    assert 0 <= result.investment_score <= 100
    assert result.score_breakdown
    assert result.monthly_income == 2_500
