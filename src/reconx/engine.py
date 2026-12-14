from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import pandas as pd

REQUIRED_COLUMNS = [
    "trade_id", "trade_date", "account", "instrument",
    "side", "quantity", "price", "currency"
]
TEXT_COLUMNS = ["trade_id", "account", "instrument", "side", "currency"]
NUMERIC_COLUMNS = ["quantity", "price"]
COMPARE_COLUMNS = ["trade_date", "account", "instrument", "side", "quantity", "price", "currency"]


@dataclass
class ReconciliationResult:
    details: pd.DataFrame
    summary: pd.DataFrame
    internal_count: int
    counterparty_count: int


def _load_frame(data: str | Path | pd.DataFrame, source_name: str) -> pd.DataFrame:
    if isinstance(data, pd.DataFrame):
        frame = data.copy()
    else:
        frame = pd.read_csv(data)
    frame.columns = [str(c).strip().lower() for c in frame.columns]

    missing = sorted(set(REQUIRED_COLUMNS) - set(frame.columns))
    if missing:
        raise ValueError(
            f"{source_name} file is missing required columns: {', '.join(missing)}"
        )

    frame = frame[REQUIRED_COLUMNS].copy()
    frame["_source_row"] = range(2, len(frame) + 2)  # header is row 1

    for col in TEXT_COLUMNS:
        frame[col] = frame[col].astype("string").str.strip()
        frame[col] = frame[col].replace("", pd.NA)

    frame["trade_date"] = pd.to_datetime(frame["trade_date"], errors="coerce").dt.date
    for col in NUMERIC_COLUMNS:
        frame[col] = pd.to_numeric(frame[col], errors="coerce")

    return frame


def _row_validation_errors(row: pd.Series) -> list[str]:
    errors = []
    for col in REQUIRED_COLUMNS:
        if pd.isna(row[col]):
            errors.append(f"MISSING_OR_INVALID_{col.upper()}")
    if not pd.isna(row["side"]) and str(row["side"]).upper() not in {"BUY", "SELL"}:
        errors.append("INVALID_SIDE")
    if not pd.isna(row["quantity"]) and row["quantity"] <= 0:
        errors.append("NON_POSITIVE_QUANTITY")
    if not pd.isna(row["price"]) and row["price"] < 0:
        errors.append("NEGATIVE_PRICE")
    return errors


def reconcile(
    internal_data: str | Path | pd.DataFrame,
    counterparty_data: str | Path | pd.DataFrame,
    quantity_tolerance: float = 0.0,
    price_tolerance: float = 0.01,
) -> ReconciliationResult:
    """
    Reconcile internal and counterparty trade files using trade_id as the
    primary matching key. Duplicate IDs are not arbitrarily matched.
    """
    if quantity_tolerance < 0 or price_tolerance < 0:
        raise ValueError("Tolerances must be zero or positive.")

    internal = _load_frame(internal_data, "Internal")
    counterparty = _load_frame(counterparty_data, "Counterparty")

    internal["_validation_errors"] = internal.apply(_row_validation_errors, axis=1)
    counterparty["_validation_errors"] = counterparty.apply(_row_validation_errors, axis=1)

    internal_valid = internal[internal["_validation_errors"].map(len).eq(0)].copy()
    cp_valid = counterparty[counterparty["_validation_errors"].map(len).eq(0)].copy()

    internal_counts = internal_valid["trade_id"].value_counts()
    cp_counts = cp_valid["trade_id"].value_counts()
    internal_duplicates = set(internal_counts[internal_counts > 1].index)
    cp_duplicates = set(cp_counts[cp_counts > 1].index)

    records: list[dict] = []

    def add_record(trade_id, status, internal_row=None, cp_row=None, differences=None, notes=None):
        records.append({
            "trade_id": trade_id,
            "status": status,
            "internal_row": None if internal_row is None else int(internal_row["_source_row"]),
            "counterparty_row": None if cp_row is None else int(cp_row["_source_row"]),
            "differences": "; ".join(differences or []),
            "notes": notes or "",
            "internal_quantity": None if internal_row is None else internal_row["quantity"],
            "counterparty_quantity": None if cp_row is None else cp_row["quantity"],
            "internal_price": None if internal_row is None else internal_row["price"],
            "counterparty_price": None if cp_row is None else cp_row["price"],
            "internal_account": None if internal_row is None else internal_row["account"],
            "counterparty_account": None if cp_row is None else cp_row["account"],
        })

    # Invalid rows are reported individually and excluded from matching.
    for _, row in internal[internal["_validation_errors"].map(len).gt(0)].iterrows():
        add_record(row["trade_id"], "INVALID_RECORD", internal_row=row,
                   notes=", ".join(row["_validation_errors"]))
    for _, row in counterparty[counterparty["_validation_errors"].map(len).gt(0)].iterrows():
        add_record(row["trade_id"], "INVALID_RECORD", cp_row=row,
                   notes=", ".join(row["_validation_errors"]))

    # Duplicate identifiers are reported per source and excluded from matching.
    for trade_id in sorted(internal_duplicates, key=str):
        rows = internal_valid[internal_valid["trade_id"].eq(trade_id)]
        for _, row in rows.iterrows():
            add_record(trade_id, "DUPLICATE_IN_INTERNAL", internal_row=row,
                       notes=f"{len(rows)} internal rows share this trade_id")
    for trade_id in sorted(cp_duplicates, key=str):
        rows = cp_valid[cp_valid["trade_id"].eq(trade_id)]
        for _, row in rows.iterrows():
            add_record(trade_id, "DUPLICATE_IN_COUNTERPARTY", cp_row=row,
                       notes=f"{len(rows)} counterparty rows share this trade_id")

    internal_unique = internal_valid[
        ~internal_valid["trade_id"].isin(internal_duplicates)
    ].set_index("trade_id", drop=False)
    cp_unique = cp_valid[
        ~cp_valid["trade_id"].isin(cp_duplicates)
    ].set_index("trade_id", drop=False)

    # If an ID is duplicated in either source, treat that ID as ambiguous
    # across the reconciliation pair and do not also label the opposite side
    # as missing. The duplicate exception is the actionable outcome.
    ambiguous_ids = internal_duplicates | cp_duplicates
    all_ids = sorted(
        (set(internal_unique.index) | set(cp_unique.index)) - ambiguous_ids,
        key=str,
    )

    for trade_id in all_ids:
        in_row = internal_unique.loc[trade_id] if trade_id in internal_unique.index else None
        cp_row = cp_unique.loc[trade_id] if trade_id in cp_unique.index else None

        if in_row is None:
            add_record(trade_id, "MISSING_IN_INTERNAL", cp_row=cp_row)
            continue
        if cp_row is None:
            add_record(trade_id, "MISSING_IN_COUNTERPARTY", internal_row=in_row)
            continue

        differences = []
        for col in ["trade_date", "account", "instrument", "side", "currency"]:
            left = in_row[col]
            right = cp_row[col]
            if col == "side":
                left, right = str(left).upper(), str(right).upper()
            if left != right:
                differences.append(col.upper())

        if abs(float(in_row["quantity"]) - float(cp_row["quantity"])) > quantity_tolerance:
            differences.append("QUANTITY")
        if abs(float(in_row["price"]) - float(cp_row["price"])) > price_tolerance:
            differences.append("PRICE")

        status = "MATCHED" if not differences else "FIELD_MISMATCH"
        add_record(trade_id, status, in_row, cp_row, differences=differences)

    details = pd.DataFrame(records)
    if details.empty:
        details = pd.DataFrame(columns=[
            "trade_id", "status", "internal_row", "counterparty_row",
            "differences", "notes", "internal_quantity", "counterparty_quantity",
            "internal_price", "counterparty_price", "internal_account", "counterparty_account"
        ])

    status_order = [
        "MATCHED", "FIELD_MISMATCH", "MISSING_IN_COUNTERPARTY",
        "MISSING_IN_INTERNAL", "DUPLICATE_IN_INTERNAL",
        "DUPLICATE_IN_COUNTERPARTY", "INVALID_RECORD"
    ]
    counts = details["status"].value_counts().to_dict() if not details.empty else {}
    summary = pd.DataFrame([
        {"status": status, "count": int(counts.get(status, 0))}
        for status in status_order
    ])
    summary = summary[summary["count"] > 0].reset_index(drop=True)

    return ReconciliationResult(
        details=details,
        summary=summary,
        internal_count=len(internal),
        counterparty_count=len(counterparty),
    )


def reconcile_csv(
    internal_path: str | Path,
    counterparty_path: str | Path,
    output_path: str | Path,
    quantity_tolerance: float = 0.0,
    price_tolerance: float = 0.01,
) -> ReconciliationResult:
    result = reconcile(
        internal_path, counterparty_path,
        quantity_tolerance=quantity_tolerance,
        price_tolerance=price_tolerance,
    )
    result.details.to_csv(output_path, index=False)
    return result
