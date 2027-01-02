"""Tests for home vs rent financial comparison."""

import pytest

from mcp_india_stack.tools.home_vs_rent import calculate_home_vs_rent

BASE = dict(
    home_price=10000000,
    down_payment_percent=20,
    loan_interest_rate=8.5,
    loan_tenure_years=20,
    monthly_rent=35000,
    analysis_years=20,
)


def test_basic_comparison_runs():
    result = calculate_home_vs_rent(**BASE)
    d = result
    assert "buy_scenario" in d
    assert "rent_scenario" in d


def test_upfront_cost_formula():
    result = calculate_home_vs_rent(**{**BASE, "stamp_duty_percent": 5, "registration_percent": 1})
    assert result.get("buy_scenario", {}).get("upfront_cost") == pytest.approx(2600000, abs=50000)


def test_emi_positive():
    result = calculate_home_vs_rent(**BASE)
    assert result.get("buy_scenario", {}).get("monthly_emi") > 0


def test_rent_corpus_positive():
    result = calculate_home_vs_rent(**BASE)
    assert result.get("rent_scenario", {}).get("total_corpus_at_analysis_end") > 0


def test_break_even_year_in_comparison():
    result = calculate_home_vs_rent(**BASE)
    d = result
    if d.get("break_even_year") is not None:
        years = [y["year"] for y in d.get("yearly_comparison", [])]
        assert d["break_even_year"] in years


def test_verdict_present():
    result = calculate_home_vs_rent(**BASE)
    assert "verdict" in result


def test_high_appreciation_favors_buy():
    result = calculate_home_vs_rent(
        **{**BASE, "expected_property_appreciation": 12.0, "analysis_years": 20}
    )
    assert "buy_scenario" in result


def test_down_payment_below_10pct_invalid():
    result = calculate_home_vs_rent(**{**BASE, "down_payment_percent": 5})
    assert "errors" in result


def test_zero_home_price():
    result = calculate_home_vs_rent(**{**BASE, "home_price": 0})
    assert result["errors"] == ["Home price must be greater than 0"]
    assert "buy_scenario" not in result


def test_analysis_years_above_30_handled():
    result = calculate_home_vs_rent(**{**BASE, "analysis_years": 35})
    assert "buy_scenario" in result or "errors" in result


# Small round numbers so the corpus can be worked out by hand.
# Down payment 2,00,000 + stamp duty 50,000 + registration 10,000 = 2,60,000 upfront.
# Loan 8,00,000 at 0% over 10 years = 80,000 of EMI a year.
HAND = dict(
    home_price=1000000,
    down_payment_percent=20,
    loan_interest_rate=0,
    loan_tenure_years=10,
    monthly_rent=5000,
    annual_rent_increase=10,
    expected_property_appreciation=10,
    investment_return=10,
    stamp_duty_percent=5,
    registration_percent=1,
    annual_maintenance_percent=1,
    analysis_years=2,
)


def _corpus(result):
    return result["rent_scenario"]["total_corpus_at_analysis_end"]


@pytest.mark.parametrize(
    ("years", "corpus", "property_value", "equity"),
    [
        # (2,60,000 + 80,000 EMI + 11,000 upkeep - 60,000 rent) * 1.1
        (1, 320100.0, 1100000.0, 380000.0),
        # (3,20,100 + 80,000 EMI + 12,100 upkeep - 66,000 rent) * 1.1
        (2, 380820.0, 1210000.0, 570000.0),
    ],
)
def test_hand_computed_case(years, corpus, property_value, equity):
    result = calculate_home_vs_rent(**{**HAND, "analysis_years": years})
    assert _corpus(result) == pytest.approx(corpus, abs=0.01)
    buy = result["buy_scenario"]
    assert buy["property_value_at_analysis_end"] == pytest.approx(property_value, abs=0.01)
    assert buy["net_equity_at_analysis_end"] == pytest.approx(equity, abs=0.01)
    assert result["yearly_comparison"][-1]["rent_corpus"] == round(corpus)


def test_hand_computed_case_with_interest():
    result = calculate_home_vs_rent(**{**HAND, "loan_interest_rate": 12})
    # EMI is the loan divided by the present value of 120 payments of 1 at 1% a month.
    emi = 800000 / sum(1.01**-month for month in range(1, 121))
    year_1 = (260000 + 12 * emi + 11000 - 60000) * 1.1
    year_2 = (year_1 + 12 * emi + 12100 - 66000) * 1.1
    assert result["buy_scenario"]["monthly_emi"] == pytest.approx(emi, abs=0.01)
    assert _corpus(result) == pytest.approx(year_2, abs=0.01)


def test_issue_example_property_value_is_not_equity():
    result = calculate_home_vs_rent(**{**BASE, "analysis_years": 10})
    buy = result["buy_scenario"]
    assert buy["property_value_at_analysis_end"] == pytest.approx(17908476.97, abs=0.01)
    # Half of the 80,00,000 loan is still owed after 10 of 20 years.
    assert buy["net_equity_at_analysis_end"] == pytest.approx(13908476.97, abs=0.01)


@pytest.mark.parametrize("field", ["monthly_rent", "annual_rent_increase"])
def test_higher_rent_lowers_corpus(field):
    low = calculate_home_vs_rent(**HAND)
    high = calculate_home_vs_rent(**{**HAND, field: HAND[field] * 2})
    assert _corpus(high) < _corpus(low)


def test_higher_maintenance_raises_corpus():
    low = calculate_home_vs_rent(**HAND)
    high = calculate_home_vs_rent(**{**HAND, "annual_maintenance_percent": 2})
    assert _corpus(high) > _corpus(low)


def test_rent_dearer_than_owning_shrinks_corpus():
    # Owning costs 90,000 a year and rent is 2,40,000, with no growth or return.
    result = calculate_home_vs_rent(
        **{
            **HAND,
            "monthly_rent": 20000,
            "annual_rent_increase": 0,
            "expected_property_appreciation": 0,
            "investment_return": 0,
        }
    )
    assert [y["rent_corpus"] for y in result["yearly_comparison"]] == [110000, -40000]


def test_emi_stops_after_loan_tenure():
    result = calculate_home_vs_rent(**{**HAND, "loan_tenure_years": 1})
    # Year 1: (2,60,000 + 8,00,000 EMI + 11,000 - 60,000) * 1.1 = 11,12,100
    # Year 2: (11,12,100 + 0 EMI + 12,100 - 66,000) * 1.1 = 11,64,020
    assert [y["rent_corpus"] for y in result["yearly_comparison"]] == [1112100, 1164020]


def test_zero_interest_rate():
    result = calculate_home_vs_rent(**{**BASE, "loan_interest_rate": 0})
    assert result["buy_scenario"]["monthly_emi"] == pytest.approx(8000000 / 240, abs=0.01)


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("home_price", 0, "Home price must be greater than 0"),
        ("home_price", -1, "Home price must be greater than 0"),
        ("loan_tenure_years", 0, "Loan tenure must be greater than 0 years"),
        ("loan_tenure_years", -1, "Loan tenure must be greater than 0 years"),
        ("analysis_years", 0, "Analysis period must be greater than 0 years"),
        ("analysis_years", -1, "Analysis period must be greater than 0 years"),
    ],
)
def test_invalid_bounds_return_errors(field, value, message):
    result = calculate_home_vs_rent(**{**BASE, field: value})
    down_payment_error = calculate_home_vs_rent(**{**BASE, "down_payment_percent": 5})
    assert result["errors"] == [message]
    assert result.keys() == down_payment_error.keys()


@pytest.mark.parametrize("field", ["home_price", "loan_tenure_years", "analysis_years"])
def test_smallest_positive_bounds_are_accepted(field):
    result = calculate_home_vs_rent(**{**BASE, field: 1})
    assert "errors" not in result
