from __future__ import annotations

import sqlite3
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd


def save_run(db_path: str | Path, result, quantity_tolerance: float, price_tolerance: float) -> int:
    """Persist a reconciliation run and its detail rows to a local SQLite database."""
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)

    with sqlite3.connect(db_path) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS reconciliation_runs (
                run_id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                internal_count INTEGER NOT NULL,
                counterparty_count INTEGER NOT NULL,
                quantity_tolerance REAL NOT NULL,
                price_tolerance REAL NOT NULL,
                summary_json TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS reconciliation_details (
                detail_id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id INTEGER NOT NULL,
                trade_id TEXT,
                status TEXT NOT NULL,
                internal_row INTEGER,
                counterparty_row INTEGER,
                differences TEXT,
                notes TEXT,
                internal_quantity REAL,
                counterparty_quantity REAL,
                internal_price REAL,
                counterparty_price REAL,
                internal_account TEXT,
                counterparty_account TEXT,
                FOREIGN KEY(run_id) REFERENCES reconciliation_runs(run_id)
            )
        """)
        cursor = conn.execute(
            """INSERT INTO reconciliation_runs
            (created_at, internal_count, counterparty_count, quantity_tolerance,
             price_tolerance, summary_json)
            VALUES (?, ?, ?, ?, ?, ?)""",
            (
                datetime.now(timezone.utc).isoformat(),
                result.internal_count,
                result.counterparty_count,
                quantity_tolerance,
                price_tolerance,
                result.summary.to_json(orient="records"),
            ),
        )
        run_id = int(cursor.lastrowid)

        if not result.details.empty:
            rows = []
            for row in result.details.itertuples(index=False):
                rows.append((
                    run_id, row.trade_id, row.status, row.internal_row,
                    row.counterparty_row, row.differences, row.notes,
                    _number_or_none(row.internal_quantity),
                    _number_or_none(row.counterparty_quantity),
                    _number_or_none(row.internal_price),
                    _number_or_none(row.counterparty_price),
                    _text_or_none(row.internal_account),
                    _text_or_none(row.counterparty_account),
                ))
            conn.executemany("""
                INSERT INTO reconciliation_details
                (run_id, trade_id, status, internal_row, counterparty_row,
                 differences, notes, internal_quantity, counterparty_quantity,
                 internal_price, counterparty_price, internal_account, counterparty_account)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, rows)
        conn.commit()
        return run_id


def _number_or_none(value):
    return None if pd.isna(value) else float(value)


def _text_or_none(value):
    return None if pd.isna(value) else str(value)


def get_recent_runs(db_path: str | Path, limit: int = 10) -> pd.DataFrame:
    if not Path(db_path).exists():
        return pd.DataFrame()
    with sqlite3.connect(db_path) as conn:
        return pd.read_sql_query(
            """SELECT run_id, created_at, internal_count, counterparty_count,
                      quantity_tolerance, price_tolerance
               FROM reconciliation_runs ORDER BY run_id DESC LIMIT ?""",
            conn, params=(limit,)
        )
