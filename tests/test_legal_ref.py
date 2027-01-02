"""Tests for legal reference tools."""

from __future__ import annotations

from mcp_india_stack.tools.bare_act import (
    decode_ipc_bns_crosswalk,
    lookup_bns_section,
    lookup_crpc_section,
    lookup_evidence_act_section,
    lookup_ipc_section,
)
from mcp_india_stack.tools.cnr import decode_cnr_number
from mcp_india_stack.tools.court_establishment import lookup_court_establishment_code
from mcp_india_stack.tools.court_fee import calculate_court_fee
from mcp_india_stack.tools.limitation import calculate_limitation_deadline
from mcp_india_stack.tools.stamp_duty import calculate_stamp_duty


class TestCnrDecoder:
    def test_valid_cnr(self) -> None:
        result = decode_cnr_number("DLCT010012342024")
        assert result.get("is_structurally_valid") is True
        assert result.get("state_code") == "DL"
        assert result.get("court_establishment_code") == "DLCT"
        assert result.get("filing_year") == "2024"

    def test_short_cnr(self) -> None:
        result = decode_cnr_number("DLCT01")
        assert len(result.get("errors", [])) > 0

    def test_empty_cnr(self) -> None:
        result = decode_cnr_number("")
        assert len(result.get("errors", [])) > 0


class TestCourtEstablishment:
    def test_known_code(self) -> None:
        result = lookup_court_establishment_code("DLCT")
        assert result.get("success") is True
        assert "court_name" in result

    def test_unknown_code(self) -> None:
        result = lookup_court_establishment_code("ZZZZ")
        assert result.get("success") is False


class TestBareActLookup:
    def test_ipc_section_302(self) -> None:
        result = lookup_ipc_section("302")
        assert "murder" in result.get("title", "").lower()

    def test_ipc_section_420(self) -> None:
        result = lookup_ipc_section("420")
        assert "cheat" in result.get("title", "").lower()

    def test_bns_section_exists(self) -> None:
        result = lookup_bns_section("103")
        assert result.get("success") is True

    def test_unknown_section(self) -> None:
        result = lookup_ipc_section("99999")
        assert result.get("success") is False

    def test_crpc_section(self) -> None:
        result = lookup_crpc_section("154")
        assert result.get("success") is True

    def test_evidence_act(self) -> None:
        result = lookup_evidence_act_section("65B")
        assert result.get("success") is True


class TestIpcBnsCrosswalk:
    def test_ipc_to_bns(self) -> None:
        result = decode_ipc_bns_crosswalk("302", from_act="IPC")
        assert result.get("success") is True
        assert "target_section" in result

    def test_unknown_crosswalk(self) -> None:
        result = decode_ipc_bns_crosswalk("99999", from_act="IPC")
        assert result.get("success") is False


class TestLimitation:
    def test_money_recovery(self) -> None:
        result = calculate_limitation_deadline("payment of money", "2024-01-15")
        assert result.get("matches")[0]["limitation_years"] == 3
        assert "deadline_date" in result.get("matches")[0]

    def test_unknown_suit_type(self) -> None:
        result = calculate_limitation_deadline("xyzabc", "2024-01-15")
        assert len(result.get("errors", [])) > 0 or not result.get("matched_articles")


class TestCourtFee:
    def test_maharashtra_money_suit(self) -> None:
        result = calculate_court_fee("MH", 500000.0, "money")
        assert result.get("fee_amount", 0) > 0 or result.get("calculation_basis")

    def test_unknown_state(self) -> None:
        result = calculate_court_fee("ZZ", 100000.0)
        assert len(result.get("errors", [])) > 0

    def test_declaration_suit(self) -> None:
        result = calculate_court_fee("DL", 0.0, "declaration")
        assert result.get("fee_amount", -1) >= 0

    def test_dl_probate_null_max_fee_does_not_crash(self) -> None:
        result = calculate_court_fee("DL", 500000.0, "probate")
        assert result.get("errors") == []
        assert result.get("fee_amount") == 20000.0

    def test_kl_money_suit_above_threshold_null_max_fee(self) -> None:
        result = calculate_court_fee("KL", 200000.0, "money")
        assert result.get("errors") == []
        # Marginal: 10000 base + 5% of the 100000 above the threshold.
        assert result.get("fee_amount") == 15000.0

    def test_dl_slabs_are_marginal_and_monotonic(self) -> None:
        cases = [
            (50000.0, 2000.0),  # 4% of 50000
            (60000.0, 2300.0),  # 2000 base + 3% of 10000 above 50000
            (100000.0, 3500.0),  # 2000 base + 3% of 50000
            (500000.0, 11500.0),  # 3500 base + 2% of 400000 above 100000
        ]
        fees = []
        for suit_value, expected in cases:
            result = calculate_court_fee("DL", suit_value, "money")
            assert result.get("errors") == []
            assert result.get("fee_amount") == expected, suit_value
            fees.append(result["fee_amount"])
        assert fees == sorted(fees)

    def test_ka_base_fee_slab_boundary(self) -> None:
        assert calculate_court_fee("KA", 10000.0, "money")["fee_amount"] == 500.0
        assert calculate_court_fee("KA", 10001.0, "money")["fee_amount"] == 500.04
        assert calculate_court_fee("KA", 100000.0, "money")["fee_amount"] == 4100.0
        assert calculate_court_fee("KA", 200000.0, "money")["fee_amount"] == 7100.0

    def test_mh_above_threshold_is_marginal_not_double_counted(self) -> None:
        assert calculate_court_fee("MH", 500000.0, "money")["fee_amount"] == 25000.0
        # 25000 base + 3% of the 100000 above 500000 (not 3% of the whole
        # suit value plus the base fee).
        assert calculate_court_fee("MH", 600000.0, "money")["fee_amount"] == 28000.0

    def test_fees_are_monotonic_across_suit_values(self) -> None:
        values = [0.0, 1000.0, 10000.0, 50000.0, 100000.0, 250000.0, 500000.0, 2000000.0]
        for state in ("DL", "KA", "MH", "KL"):
            fees = [calculate_court_fee(state, value, "money")["fee_amount"] for value in values]
            assert fees == sorted(fees), (state, fees)

    def test_negative_suit_value_is_rejected(self) -> None:
        result = calculate_court_fee("DL", -1.0, "money")
        errors = result.get("errors", [])
        assert any("negative" in error for error in errors)
        assert "fee_amount" not in result


class TestStampDuty:
    def test_maharashtra_sale_deed(self) -> None:
        result = calculate_stamp_duty("MH", "sale_deed", 8000000.0)
        assert result.get("duty_amount", 0) > 0
        assert result.get("total_payable", 0) > 0

    def test_unknown_state(self) -> None:
        result = calculate_stamp_duty("ZZ", "sale_deed", 100000.0)
        assert len(result.get("errors", [])) > 0

    def test_unknown_instrument(self) -> None:
        result = calculate_stamp_duty("MH", "unknown_type", 100000.0)
        assert len(result.get("errors", [])) > 0
