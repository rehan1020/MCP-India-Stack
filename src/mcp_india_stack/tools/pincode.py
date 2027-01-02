"""Pincode lookup logic."""

from __future__ import annotations

import re
from typing import Any

from mcp_india_stack.authenticity.rules import create_pincode_authenticity
from mcp_india_stack.normalization import normalize_pincode
from mcp_india_stack.tools.state_code import decode_state_code
from mcp_india_stack.utils.loader import load_pincode_index, load_state_codes

PIN_RE = re.compile(r"^[0-9]{6}$")


# Spellings that appear in the pincode dataset but not in state_codes.json.
_STATE_NAME_ALIASES = {
    "chattisgarh": "chhattisgarh",
    "pondicherry": "puducherry",
    "orissa": "odisha",
    "uttaranchal": "uttarakhand",
}


def _normalize_state_name(state_name: str) -> str:
    """Fold '&'/'and', punctuation and legacy spellings into one comparable form."""
    name = str(state_name or "").strip().lower()
    name = name.replace("&", " and ")
    name = re.sub(r"[^a-z ]+", " ", name)
    name = re.sub(r"\s+", " ", name).strip()
    return _STATE_NAME_ALIASES.get(name, name)


def _state_to_code(state_name: str) -> str | None:
    table = load_state_codes()
    lookup = {_normalize_state_name(v["state_name"]): k for k, v in table.items()}
    return lookup.get(_normalize_state_name(state_name))


def lookup_pincode(pincode: str | int) -> dict[str, Any]:
    """Lookup Indian pincode and return all mapped post offices."""
    if pincode is None:
        auth = create_pincode_authenticity(pincode="", found=False, record=None)
        return {
            "found": False,
            "errors": ["Pincode is required"],
            "valid": False,
            "authenticity": auth,
        }

    norm_result = normalize_pincode(str(pincode))
    value = norm_result["normalized_input"]

    errors: list[str] = []
    warnings: list[str] = norm_result.get("warnings", [])

    # Format validation BEFORE any lookup - reject invalid lengths immediately
    if not value.isdigit():
        auth = create_pincode_authenticity(pincode=value, found=False, record=None)
        return {
            "found": False,
            "pincode": value,
            "valid": False,
            "normalized_input": value,
            "confidence": 0.0,
            "error_reason": "Pincode must be exactly 6 digits (numeric only)",
            "errors": ["Pincode must be exactly 6 digits"],
            "warnings": warnings,
            "authenticity": auth,
        }

    if len(value) != 6:
        auth = create_pincode_authenticity(pincode=value, found=False, record=None)
        return {
            "found": False,
            "pincode": value,
            "valid": False,
            "normalized_input": value,
            "confidence": 0.0,
            "error_reason": "Pincode must be exactly 6 digits (numeric only)",
            "errors": [f"Pincode must be exactly 6 digits, got {len(value)}"],
            "warnings": warnings,
            "authenticity": auth,
        }

    records = load_pincode_index().get(value, [])
    if not records:
        auth = create_pincode_authenticity(pincode=value, found=False, record=None)
        return {
            "found": False,
            "pincode": value,
            "valid": False,
            "normalized_input": value,
            "confidence": 0.0,
            "error_reason": "Pincode not found in bundled dataset",
            "errors": ["Pincode not found in bundled dataset"],
            "warnings": warnings,
            "authenticity": auth,
        }

    state = records[0].get("StateName", "")
    district = records[0].get("DistrictName", "")
    region = records[0].get("Region", "")
    circle = records[0].get("Circle", "")
    division = records[0].get("Division", "")

    inconsistent_states = {r.get("StateName", "") for r in records}
    if len(inconsistent_states) > 1:
        warnings.append("Data quality warning: multiple states found for same pincode")

    state_code = _state_to_code(state)
    state_meta = decode_state_code(state_code) if state_code else {"found": False}

    offices = [
        {
            "name": r.get("OfficeName", ""),
            "type": r.get("OfficeType", ""),
            "delivery": r.get("Delivery", ""),
            "taluk": r.get("Taluk", ""),
        }
        for r in records
    ]

    auth = create_pincode_authenticity(
        pincode=value, found=True, record=records[0] if records else None
    )

    state_data = state_meta.get("data")
    state_code_value = state_data.get("state_code") if isinstance(state_data, dict) else None

    return {
        "found": True,
        "pincode": value,
        "valid": True,
        "normalized_input": value,
        "confidence": 0.65,
        "state": state,
        "district": district,
        "region": region,
        "circle": circle,
        "division": division,
        "state_code": state_code_value,
        "post_offices": offices,
        "errors": errors,
        "warnings": warnings,
        "authenticity": auth,
    }
