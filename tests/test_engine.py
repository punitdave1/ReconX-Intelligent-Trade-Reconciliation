import pandas as pd
import pytest

from reconx.engine import reconcile

def frame(rows):
    return pd.DataFrame(rows, columns=[
        "trade_id", "trade_date", "account", "instrument",
        "side", "quantity", "price", "currency"
    ])

def test_matched_trade():
    internal = frame([["T1", "2026-01-02", "A1", "ABC", "BUY", 10, 100, "INR"]])
    cp = frame([["T1", "2026-01-02", "A1", "ABC", "BUY", 10, 100, "INR"]])
    result = reconcile(internal, cp)
    assert result.details.iloc[0]["status"] == "MATCHED"

def test_price_mismatch_over_tolerance():
    internal = frame([["T1", "2026-01-02", "A1", "ABC", "BUY", 10, 100, "INR"]])
    cp = frame([["T1", "2026-01-02", "A1", "ABC", "BUY", 10, 101, "INR"]])
    result = reconcile(internal, cp, price_tolerance=0.05)
    assert result.details.iloc[0]["status"] == "FIELD_MISMATCH"
    assert "PRICE" in result.details.iloc[0]["differences"]

def test_missing_counterparty_trade():
    internal = frame([["T1", "2026-01-02", "A1", "ABC", "BUY", 10, 100, "INR"]])
    cp = frame([])
    result = reconcile(internal, cp)
    assert result.details.iloc[0]["status"] == "MISSING_IN_COUNTERPARTY"

def test_duplicate_trade_id_is_flagged():
    internal = frame([
        ["T1", "2026-01-02", "A1", "ABC", "BUY", 10, 100, "INR"],
        ["T1", "2026-01-02", "A1", "ABC", "BUY", 10, 100, "INR"],
    ])
    cp = frame([["T1", "2026-01-02", "A1", "ABC", "BUY", 10, 100, "INR"]])
    result = reconcile(internal, cp)
    assert set(result.details["status"]) == {"DUPLICATE_IN_INTERNAL"}

def test_invalid_quantity_is_flagged():
    internal = frame([["T1", "2026-01-02", "A1", "ABC", "BUY", -2, 100, "INR"]])
    cp = frame([])
    result = reconcile(internal, cp)
    assert result.details.iloc[0]["status"] == "INVALID_RECORD"
    assert "NON_POSITIVE_QUANTITY" in result.details.iloc[0]["notes"]

def test_negative_tolerance_rejected():
    internal = frame([])
    cp = frame([])
    with pytest.raises(ValueError):
        reconcile(internal, cp, price_tolerance=-1)
