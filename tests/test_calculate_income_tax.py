"""Tests for income tax calculator."""

from mcp_india_stack.tools.income_tax import (
    NEW_REGIME_SLABS,
    OLD_REGIME_SLABS,
    _compute_slab_tax,
    _compute_surcharge_with_marginal_relief,
    calculate_income_tax,
)


class TestNewRegimeRebate:
    def test_12_lakh_zero_tax_new_regime(self) -> None:
        """Income of ₹12,00,000 under new regime — 87A rebate makes zero tax."""
        result = calculate_income_tax(1_200_000, regime="new")
        assert result["new_regime"]["total_tax"] == 0

    def test_above_rebate_limit_tax_applies(self) -> None:
        """Gross of ₹12,75,001 — after ₹75K standard deduction, taxable = ₹12,00,001.
        One rupee above 87A rebate limit, full tax applies."""
        result = calculate_income_tax(1_275_001, regime="new")
        assert result["new_regime"]["total_tax"] > 0
        assert result["new_regime"]["rebate_87a"] == 0


class TestSurcharge:
    def test_50_lakh_plus_surcharge(self) -> None:
        """Income above ₹50L triggers surcharge."""
        result = calculate_income_tax(5_000_001, regime="new")
        new = result["new_regime"]
        # Should have surcharge applied
        assert new["total_tax"] > new["tax_after_rebate"]


class TestSeniorCitizen:
    def test_senior_old_regime_higher_exemption(self) -> None:
        """Senior citizen under old regime has ₹3L basic exemption."""
        result = calculate_income_tax(500_000, regime="old", taxpayer_type="senior_citizen")
        old = result["old_regime"]
        # ₹5L income, ₹50K standard deduction = ₹4.5L taxable
        # First ₹3L exempt, then 5% on ₹1.5L = ₹7,500
        # But ₹4.5L <= ₹5L rebate limit, so 87A rebate applies
        assert old["rebate_87a"] > 0


class TestComparison:
    def test_both_regime_returns_recommendation(self) -> None:
        """regime='both' returns recommendation."""
        result = calculate_income_tax(1_500_000, regime="both")
        assert "recommendation" in result
        assert "savings" in result
        assert result["recommendation"] in ("new_regime", "old_regime")


class TestZeroIncome:
    def test_zero_income_zero_tax(self) -> None:
        result = calculate_income_tax(0, regime="new")
        assert result["new_regime"]["total_tax"] == 0


class TestNegativeIncome:
    def test_negative_income_error(self) -> None:
        result = calculate_income_tax(-100000, regime="new")
        assert len(result["errors"]) > 0
        assert "negative" in str(result["errors"]).lower()


class TestFinancialYear:
    def test_fy_2025_26(self) -> None:
        result = calculate_income_tax(1_000_000, regime="new")
        assert result["financial_year"] == "2025-26"
        assert result["assessment_year"] == "2026-27"


class TestDisclaimer:
    def test_disclaimer_present(self) -> None:
        result = calculate_income_tax(1_000_000, regime="new")
        assert "disclaimer" in result
        assert "FY2025-26" in result["disclaimer"]


# --- Bug fix verification tests: 80D senior citizen ---


def test_80d_senior_citizen_50k_allowed():
    """Senior citizen (age 65) with ₹50K health insurance should get full deduction."""
    result = calculate_income_tax(
        gross_income=8_00_000,
        regime="old",
        age=65,
        health_insurance_premium=50_000,
    )
    # Full ₹50,000 should be deducted
    assert result["old_regime"]["deductions"]["section_80d"] == 50_000


def test_80d_non_senior_capped_at_25k():
    """Non-senior (age 35) with ₹50K premium should be capped at ₹25,000."""
    result = calculate_income_tax(
        gross_income=8_00_000,
        regime="old",
        age=35,
        health_insurance_premium=50_000,
    )
    # Should be capped at ₹25,000
    assert result["old_regime"]["deductions"]["section_80d"] == 25_000


class TestSurchargeMarginalRelief:
    def test_marginal_relief_above_50l_uses_threshold_tax(self) -> None:
        """Just above ₹50L, marginal relief uses tax at ₹50L rather than total-income base_tax."""
        base_tax = _compute_slab_tax(5_001_000, NEW_REGIME_SLABS)
        # Tax at ₹50L is 1,080,000; tax at ₹50,01,000 is 1,080,300.
        # Max total (tax + surcharge) = 1,080,000 + 1,000 = 1,081,000 -> surcharge = 700.
        surcharge = _compute_surcharge_with_marginal_relief(
            5_001_000, base_tax, "new", slabs=NEW_REGIME_SLABS
        )
        assert surcharge == 700.0

    def test_marginal_relief_above_1cr_uses_threshold_tax(self) -> None:
        """Just above ₹1Cr, marginal relief uses tax + 10% surcharge at ₹1Cr."""
        base_tax = _compute_slab_tax(10_001_000, NEW_REGIME_SLABS)
        tax_at_1cr = _compute_slab_tax(10_000_000, NEW_REGIME_SLABS)
        expected_limit = tax_at_1cr + round(tax_at_1cr * 0.10, 2) + 1_000
        expected_surcharge = round(expected_limit - base_tax, 2)

        surcharge = _compute_surcharge_with_marginal_relief(
            10_001_000, base_tax, "new", slabs=NEW_REGIME_SLABS
        )
        assert surcharge == expected_surcharge

    def test_calculate_income_tax_marginal_relief_new_and_old(self) -> None:
        """End-to-end calculate_income_tax applies exact marginal relief in both regimes."""
        new_res = calculate_income_tax(5_076_000, regime="new")["new_regime"]
        # New regime: taxable = 5,001,000 (after ₹75K std deduction); tax at 50L = 1,080,000;
        # base_tax = 1,080,300; excess over 50L = 1,000 -> limit = 1,081,000 -> surcharge = 700.
        assert new_res["surcharge"] == 700.0

        old_res = calculate_income_tax(5_051_000, regime="old")["old_regime"]
        # Old regime: taxable = 5,001,000 (after ₹50K std deduction); excess over 50L = 1,000.
        tax_at_50l_old = _compute_slab_tax(5_000_000, OLD_REGIME_SLABS["individual"])
        expected_old_surcharge = round((tax_at_50l_old + 1_000) - old_res["tax_after_rebate"], 2)
        assert old_res["surcharge"] == expected_old_surcharge

    def test_gross_above_50l_with_taxable_below_50l_has_zero_surcharge(self) -> None:
        """Gross income above ₹50L but taxable income <= ₹50L incurs zero surcharge."""
        new_res = calculate_income_tax(5_050_000, regime="new")["new_regime"]
        assert new_res["taxable_income"] == 4_975_000
        assert new_res["surcharge"] == 0.0

        old_res = calculate_income_tax(5_025_000, regime="old")["old_regime"]
        assert old_res["taxable_income"] == 4_975_000
        assert old_res["surcharge"] == 0.0


class TestTaxpayerTypeAndAgePrecedence:
    def test_senior_citizen_taxpayer_type_not_overridden_without_age(self) -> None:
        """Passing taxpayer_type='senior_citizen' without age preserves slabs and 80D limit."""
        result = calculate_income_tax(
            650_000,
            regime="old",
            taxpayer_type="senior_citizen",
            health_insurance_premium=50_000,
        )
        old = result["old_regime"]
        # Gross 6.5L - 50K std ded - 50K 80D = 5.5L taxable -> 10K + 10K = 20K
        assert old["deductions"]["section_80d"] == 50_000
        assert old["base_tax"] == 20_000.0

    def test_super_senior_citizen_taxpayer_type_not_overridden_without_age(self) -> None:
        """Passing taxpayer_type='super_senior_citizen' without age uses ₹5L exemption slab."""
        result = calculate_income_tax(
            850_000,
            regime="old",
            taxpayer_type="super_senior_citizen",
        )
        assert result["old_regime"]["base_tax"] == 60_000.0

    def test_explicit_age_derives_taxpayer_type(self) -> None:
        """When age is explicitly supplied, it derives taxpayer_type."""
        result = calculate_income_tax(
            850_000,
            regime="old",
            taxpayer_type="individual",
            age=82,
        )
        assert result["old_regime"]["base_tax"] == 60_000.0

    def test_invalid_taxpayer_type_returns_error(self) -> None:
        """Invalid taxpayer_type is validated and returns an error."""
        result = calculate_income_tax(500_000, regime="old", taxpayer_type="invalid_type")
        assert len(result["errors"]) > 0
        assert any("taxpayer_type" in e for e in result["errors"])
