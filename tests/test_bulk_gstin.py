"""Regression coverage for bulk GSTIN counts."""

import pytest

from mcp_india_stack.tools import bulk_gstin


@pytest.mark.parametrize(
    ("gstins", "valid_count", "invalid_count"),
    [
        (["27AAPFU0939F1ZV"], 1, 0),
        (["27AAPFU0939F1ZX"], 0, 1),
        (["27AAPFU0939F1ZV", "27AAPFU0939F1ZV"], 2, 0),
        (["27AAPFU0939F1ZX", "27AAPFU0939F1ZV", "INVALID"], 1, 2),
    ],
)
def test_bulk_gstin_counts(
    gstins: list[str], valid_count: int, invalid_count: int
) -> None:
    response = bulk_gstin.bulk_validate_gstin(gstins)
    assert response["success"] is True
    data = response["data"]
    assert data["valid_count"] == valid_count
    assert data["invalid_count"] == invalid_count
    assert data["total"] == valid_count + invalid_count
    assert [r["data"]["gstin"] for r in data["results"]] == gstins


def test_bulk_gstin_counts_failed_item_as_invalid(monkeypatch: pytest.MonkeyPatch) -> None:
    original = bulk_gstin.core_validate_gstin

    def validate(gstin: str):
        if gstin == "FAIL":
            raise ValueError("test failure")
        return original(gstin)

    monkeypatch.setattr(bulk_gstin, "core_validate_gstin", validate)
    response = bulk_gstin.bulk_validate_gstin(["FAIL", "27AAPFU0939F1ZV"])
    data = response["data"]
    assert data["valid_count"] == 1
    assert data["invalid_count"] == 1
    assert data["results"][0]["valid"] is False
    assert data["results"][1]["data"]["valid"] is True
