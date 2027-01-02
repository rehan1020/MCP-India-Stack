"""Tests for GST late fee calculator."""

import pytest

from mcp_india_stack.tools.gst_late_fee import calculate_gst_late_fee


class TestGSTR3B:
    def test_gstr3b_standard(self):
        result = calculate_gst_late_fee(
            return_type="GSTR3B", days_delayed=20, annual_turnover=20000000, has_nil_liability=False
        )
        assert "errors" not in result
        assert result["return_type"] == "GSTR3B"
        assert result["daily_fee"] == 50

    def test_gstr3b_nil_return(self):
        result = calculate_gst_late_fee(
            return_type="GSTR3B", days_delayed=20, annual_turnover=20000000, has_nil_liability=True
        )
        assert "errors" not in result
        assert result["daily_fee"] == 20  # Fixed: was 25, now correct ₹20

    def test_gstr3b_small_turnover_cap_2000(self):
        result = calculate_gst_late_fee(
            return_type="GSTR3B",
            days_delayed=200,
            annual_turnover=10000000,
            has_nil_liability=False,
        )
        assert result["total_late_fee"] <= 2000

    def test_gstr3b_medium_turnover_cap_5000(self):
        result = calculate_gst_late_fee(
            return_type="GSTR3B",
            days_delayed=200,
            annual_turnover=30000000,
            has_nil_liability=False,
        )
        assert result["total_late_fee"] <= 5000

    def test_gstr3b_large_turnover_cap_10000(self):
        result = calculate_gst_late_fee(
            return_type="GSTR3B",
            days_delayed=200,
            annual_turnover=100000000,
            has_nil_liability=False,
        )
        assert result["total_late_fee"] <= 10000


class TestGSTR1:
    def test_gstr1_standard(self):
        result = calculate_gst_late_fee(
            return_type="GSTR1", days_delayed=10, annual_turnover=10000000
        )
        assert "errors" not in result
        assert result["daily_fee"] == 50

    def test_gstr1_nil(self):
        result = calculate_gst_late_fee(
            return_type="GSTR1", days_delayed=10, annual_turnover=10000000, has_nil_liability=True
        )
        assert result["daily_fee"] == 20  # Fixed: was 25


class TestGSTR9:
    def test_gstr9_basic(self):
        result = calculate_gst_late_fee(
            return_type="GSTR9", days_delayed=10, annual_turnover=10000000
        )
        assert "errors" not in result
        assert result["daily_fee"] == 50
        assert result["total_late_fee"] == 500

    def test_gstr9_cgst_sgst_split(self):
        result = calculate_gst_late_fee(
            return_type="GSTR9", days_delayed=10, annual_turnover=10000000
        )
        assert result["cgst_fee"] == result["sgst_fee"]


class TestZeroDelay:
    def test_zero_days_delayed(self):
        result = calculate_gst_late_fee(
            return_type="GSTR3B", days_delayed=0, annual_turnover=10000000
        )
        assert result["total_late_fee"] == 0


class TestInvalidInputs:
    def test_invalid_return_type(self):
        result = calculate_gst_late_fee(
            return_type="GSTR5", days_delayed=10, annual_turnover=10000000
        )
        assert "errors" in result

    def test_negative_days(self):
        result = calculate_gst_late_fee(
            return_type="GSTR3B", days_delayed=-5, annual_turnover=10000000
        )
        assert "errors" in result


# ---- Bug 5 regression: GSTR9 cap + nil rate ----


def test_gstr9_cap_enforced():
    """500 days late, turnover ₹20L → cap = ₹20L × 0.04% = ₹800."""
    result = calculate_gst_late_fee("GSTR9", 500, 20_00_000)
    # Cap = 20,00,000 × 0.04 / 100 = 800
    # Uncapped = 50 × 500 = 25,000
    assert result["total_late_fee"] == 800  # capped


def test_gstr9_cap_small_turnover():
    """GSTR9 cap on very small turnover."""
    result = calculate_gst_late_fee("GSTR9", 100, 2_00_000)
    # Cap = 2,00,000 × 0.04 / 100 = 80
    # Uncapped = 50 × 100 = 5,000
    assert result["total_late_fee"] == 80


def test_nil_return_fee_is_20_per_day():
    result = calculate_gst_late_fee("GSTR3B", 10, 50_00_000, has_nil_liability=True)
    assert result["daily_fee"] == 20
    assert result["total_late_fee"] == 200


def test_regular_return_fee_is_50_per_day():
    result = calculate_gst_late_fee("GSTR3B", 5, 50_00_000, has_nil_liability=False)
    assert result["daily_fee"] == 50
    assert result["total_late_fee"] == 250


# ---- Issue #75: nil-return cap and GSTR-9 slabs ----


@pytest.mark.parametrize("return_type", ["GSTR1", "GSTR3B"])
@pytest.mark.parametrize("turnover", [1_00_00_000, 3_00_00_000, 10_00_00_000])
def test_nil_return_capped_at_500_for_any_turnover(return_type, turnover):
    result = calculate_gst_late_fee(return_type, 200, turnover, has_nil_liability=True)
    assert result["fee_cap"] == 500
    assert result["total_late_fee"] == 500
    assert result["cgst_fee"] == result["sgst_fee"] == 250


@pytest.mark.parametrize(
    ("days", "expected"),
    [(24, 480), (25, 500), (26, 500)],
)
def test_nil_return_reaches_cap_on_day_25(days, expected):
    result = calculate_gst_late_fee("GSTR3B", days, 1_00_00_000, has_nil_liability=True)
    assert result["total_late_fee"] == expected


@pytest.mark.parametrize(
    ("turnover", "daily_fee", "fee_cap"),
    [
        (5_00_00_000, 50, 20_000),
        (5_00_00_001, 100, 20_000),
        (20_00_00_000, 100, 80_000),
        (20_00_00_001, 200, 10_00_000),
    ],
)
def test_gstr9_slab_boundaries(turnover, daily_fee, fee_cap):
    result = calculate_gst_late_fee("GSTR9", 10, turnover)
    assert result["daily_fee"] == daily_fee
    assert result["fee_cap"] == pytest.approx(fee_cap, abs=1)
    assert result["total_late_fee"] == daily_fee * 10


def test_gstr9_ignores_nil_flag():
    """The ₹500 nil cap covers GSTR-1 and GSTR-3B, not GSTR-9."""
    nil = calculate_gst_late_fee("GSTR9", 30, 10_00_00_000, has_nil_liability=True)
    assert nil["total_late_fee"] == 3_000


@pytest.mark.parametrize("return_type", ["GSTR1", "GSTR3B", "GSTR9"])
def test_negative_turnover_is_rejected(return_type):
    result = calculate_gst_late_fee(return_type, 10, -1_00_00_000)
    assert result["errors"] == ["annual_turnover cannot be negative"]
    assert "total_late_fee" not in result
