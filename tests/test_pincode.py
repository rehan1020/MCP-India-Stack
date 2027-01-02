from mcp_india_stack.tools.pincode import lookup_pincode


def test_lookup_pincode_invalid() -> None:
    result = lookup_pincode("abc")
    assert result["found"] is False


def test_lookup_pincode_known() -> None:
    result = lookup_pincode("110001")
    assert "found" in result


def test_lookup_pincode_non_numeric() -> None:
    result = lookup_pincode("ABCDEF")
    assert result["found"] is False
    assert len(result.get("errors", [])) > 0


def test_lookup_pincode_5_digits() -> None:
    result = lookup_pincode("40000")
    assert result["found"] is False


def test_lookup_pincode_7_digits() -> None:
    result = lookup_pincode("4000011")
    assert result["found"] is False


def test_lookup_pincode_not_found() -> None:
    result = lookup_pincode("000000")
    assert result["found"] is False
    assert "not found" in str(result.get("errors", [])).lower()


def test_lookup_pincode_none_input() -> None:
    result = lookup_pincode(None)
    assert result["found"] is False
    assert "required" in str(result.get("errors", [])).lower()


def test_lookup_pincode_5_digits_rejected_not_padded() -> None:
    result = lookup_pincode("12345")
    assert result["valid"] is False
    assert result["confidence"] == 0.0
    assert "6 digits" in result["error_reason"].lower()
    assert "not found" not in result["error_reason"].lower()


def test_lookup_pincode_4_digits_rejected() -> None:
    result = lookup_pincode("4000")
    assert result["valid"] is False
    assert "6 digits" in result["error_reason"].lower()


def test_lookup_pincode_7_digits_rejected() -> None:
    result = lookup_pincode("4000011")
    assert result["valid"] is False
    assert "6 digits" in result["error_reason"].lower()


def test_lookup_pincode_6_digits_still_works() -> None:
    result = lookup_pincode("400001")
    assert result["valid"] is True
    assert result["normalized_input"] == "400001"


def test_lookup_pincode_extracts_digits() -> None:
    # 110 001 ABC -> 110001
    result = lookup_pincode("110 001 (Delhi)")
    assert "found" in result
    assert result["normalized_input"] == "110001"
    assert len(result["warnings"]) >= 1


def test_lookup_pincode_returns_state_code() -> None:
    """The state code must come out of the decode_state_code envelope."""
    result = lookup_pincode("400001")
    assert result["state"] == "Maharashtra"
    assert result["state_code"] == "27"


def test_state_to_code_normalizes_legacy_and_ampersand_names() -> None:
    """Names as they appear in pincode.csv.gz must map to their GST codes."""
    from mcp_india_stack.tools.pincode import _state_to_code

    assert _state_to_code("Chattisgarh") == _state_to_code("Chhattisgarh") == "22"
    assert _state_to_code("Pondicherry") == _state_to_code("Puducherry") == "34"
    assert _state_to_code("Jammu & Kashmir") == _state_to_code("Jammu and Kashmir") == "01"
    assert (
        _state_to_code("Andaman & Nicobar Islands")
        == _state_to_code("Andaman and Nicobar Islands")
        == "35"
    )


def test_state_to_code_unknown_name_returns_none() -> None:
    from mcp_india_stack.tools.pincode import _state_to_code

    assert _state_to_code("Atlantis") is None
