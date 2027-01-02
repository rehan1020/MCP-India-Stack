"""GST late fee calculator."""

from __future__ import annotations

from typing import Any

from mcp_india_stack.tools.rules_metadata import (
    attach_rule_metadata,
    validate_financial_year,
)

DISCLAIMER = "As per GST Council notifications up to 2024. Verify for any waivers."

# All amounts are CGST + SGST combined. The notifications state the CGST half.
NIL_RETURN_CAP = 500.0  # Notifications 19/2021-CT (GSTR-3B) and 20/2021-CT (GSTR-1)


def _monthly_return_fee(annual_turnover: float, has_nil_liability: bool) -> tuple[int, float]:
    """Return (daily fee, cap) for GSTR-1 and GSTR-3B."""
    if has_nil_liability:
        return 20, NIL_RETURN_CAP
    if annual_turnover <= 1_50_00_000:
        return 50, 2000.0
    if annual_turnover <= 5_00_00_000:
        return 50, 5000.0
    return 50, 10000.0


def _annual_return_fee(annual_turnover: float) -> tuple[int, float]:
    """Return (daily fee, cap) for GSTR-9.

    Notification 07/2023-CT reduces the fee up to ₹20 crore (FY 2022-23 onwards).
    Above that, the full Section 47(2) fee applies.
    """
    if annual_turnover <= 5_00_00_000:
        daily_fee, cap_percent = 50, 0.04
    elif annual_turnover <= 20_00_00_000:
        daily_fee, cap_percent = 100, 0.04
    else:
        daily_fee, cap_percent = 200, 0.50
    return daily_fee, round(annual_turnover * cap_percent / 100, 2)


def calculate_gst_late_fee(
    return_type: str,
    days_delayed: int,
    annual_turnover: float,
    has_nil_liability: bool = False,
    financial_year: str = "2025-26",
) -> dict[str, Any]:
    """Calculate GST late filing penalty.

    Args:
        return_type: "GSTR1", "GSTR3B", or "GSTR9"
        days_delayed: Number of days delayed
        annual_turnover: Annual turnover in INR. Used both for the slab (aggregate
            turnover) and for the GSTR-9 cap (turnover in the State/UT), so the GSTR-9
            cap is overstated for businesses registered in more than one State.
        has_nil_liability: True if nil return (GSTR-1 and GSTR-3B only)
        financial_year: Financial year (defaults to "2025-26")

    Returns:
        Dict with late fee breakdown.
    """
    is_valid_fy, err_resp = validate_financial_year("gst_late_fee", financial_year)
    if not is_valid_fy:
        assert err_resp is not None
        return err_resp

    errors = []
    if return_type not in ("GSTR1", "GSTR3B", "GSTR9"):
        errors.append("Invalid return_type")
    if days_delayed < 0:
        errors.append("days_delayed cannot be negative")
    if annual_turnover < 0:
        errors.append("annual_turnover cannot be negative")

    if errors:
        err_res = {"errors": errors, "disclaimer": DISCLAIMER}
        return attach_rule_metadata(err_res, "gst_late_fee", financial_year)

    if return_type == "GSTR9":
        daily_fee, cap = _annual_return_fee(annual_turnover)
    else:
        daily_fee, cap = _monthly_return_fee(annual_turnover, has_nil_liability)

    computed_fee = min(float(daily_fee * days_delayed), cap)

    cgst_fee = computed_fee / 2
    sgst_fee = computed_fee / 2

    res = {
        "return_type": return_type,
        "days_delayed": days_delayed,
        "daily_fee": daily_fee,
        "computed_fee_before_cap": daily_fee * days_delayed,
        "fee_cap": cap,
        "cgst_fee": round(cgst_fee, 2),
        "sgst_fee": round(sgst_fee, 2),
        "total_late_fee": computed_fee,
        "note": "Interest on tax liability is separate.",
        "disclaimer": DISCLAIMER,
    }
    return attach_rule_metadata(res, "gst_late_fee", financial_year)
