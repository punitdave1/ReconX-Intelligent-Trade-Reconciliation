# ReconX — Intelligent Trade Reconciliation Engine

**A Python-based post-trade reconciliation and exception-reporting application.**

ReconX compares internal and counterparty trade files, applies deterministic matching rules, identifies data-quality and trade discrepancies, and produces traceable reports for investigation. It combines capital markets domain knowledge with Python automation, financial controls, data analytics, and SQL-backed reporting.

**Technology:** Python 3.10+ · Pandas · Streamlit · SQLite · pytest

> Independent portfolio project using sample or user-provided CSV data. This is a local demonstration, not an employer production system, broker integration, or trading platform.

## Measurable impact — sample reconciliation

The following results were reproduced by running the repository's [included internal trades](data/sample/internal_trades.csv) and [counterparty trades](data/sample/counterparty_trades.csv) through the CLI with a quantity tolerance of `0` and price tolerance of `0.01`.

| Input / output metric | Result |
| --- | ---: |
| Internal trade rows | 10 |
| Counterparty trade rows | 10 |
| Reconciliation detail records | 11 |
| Matched | 8 |
| Exceptions identified | 3 |
| Match rate | 72.7% |
| Exception rate | 27.3% |

| Exception | Trade ID | Finding |
| --- | --- | --- |
| Price mismatch | `TRD1002` | Internal price 3,200.00 vs. counterparty price 3,200.50; difference of 0.50 exceeds tolerance |
| Missing in counterparty | `TRD1009` | Internal record without a corresponding counterparty record |
| Missing in internal | `TRD1011` | Counterparty record without a corresponding internal record |

A single reconciliation run generated the 11 detail records and their status summary, exported the detail CSV, and persisted the run and details in SQLite.

**Business value:** The workflow separates matched records from items requiring investigation, reducing the need to manually compare every record in the sample. It also provides source-row references and repeatable rules to support exception investigation.

The match and exception rates use the number of reconciliation detail records as the denominator, consistent with the application's match-rate calculation. A detail record is not necessarily an input row: matched pairs produce one record and invalid or duplicate rows can produce separate records. These are demonstration results, not measured production cost savings, time savings, financial exposure, throughput, or accuracy against an independently validated benchmark.

## Business problem

In post-trade operations, independently maintained internal and counterparty trade records need to be reconciled. Missing trades, inconsistent trade economics, duplicate identifiers and poor-quality source data can create uncertainty before downstream processing and settlement.

Spreadsheet-based comparisons can work at small scale, but repeating them manually makes the investigation process harder to standardize, reproduce, and trace.

ReconX demonstrates a control-oriented alternative:

- **Reconcile:** compare two trade sources by a consistent identifier using configurable numerical tolerances.
- **Detect:** distinguish missing trades, field discrepancies, duplicate IDs and invalid records.
- **Investigate:** show the trade reference, source file row numbers, differing fields and validation notes.
- **Report:** surface status counts, export CSV results, and retain the reconciliation run's metadata and detail records.

## Architecture

```mermaid
flowchart TD
    A[Internal trade CSV] --> C[Validation and normalization]
    B[Counterparty trade CSV] --> C
    C --> D[Duplicate ID detection]
    D --> E[Exact trade_id matching]
    E --> F[Field comparisons and tolerances]
    C --> G[Invalid record exceptions]
    D --> H[Duplicate ID exceptions]
    F --> I[Reconciliation result]
    G --> I
    H --> I
    I --> J[Streamlit metrics and CSV reports]
    I --> K[CLI summary and detail CSV]
    I --> L[(SQLite run and detail history)]
```

| Layer | Implementation | Responsibility |
| --- | --- | --- |
| Input and reconciliation engine | [src/reconx/engine.py](src/reconx/engine.py) | CSV/DataFrame ingestion, schema validation, normalization, duplicate detection, exact matching and exception classification |
| User interface | [app.py](app.py) | CSV upload and preview, configurable tolerances, status metrics and chart, detail view, CSV export and recent run history |
| Batch interface | [src/reconx/cli.py](src/reconx/cli.py) | Command-line reconciliation, detail CSV generation, printed status summary and database persistence |
| Persistence | [src/reconx/storage.py](src/reconx/storage.py) | SQLite tables for reconciliation runs and linked detail records |
| Quality checks | [tests/test_engine.py](tests/test_engine.py) | Six unit tests covering matching, exceptions and tolerance validation |

## Data contract

Both input files must include the following columns. Column names are normalized by trimming whitespace and converting to lowercase.

| Column | Meaning | Example |
| --- | --- | --- |
| `trade_id` | Trade reference; exact matching key | TRD1001 |
| `trade_date` | Trade date | 2026-12-01 |
| `account` | Account identifier | ACC001 |
| `instrument` | Security or contract | RELIANCE |
| `side` | BUY or SELL | BUY |
| `quantity` | Positive trade quantity | 10 |
| `price` | Non-negative trade price | 1450.00 |
| `currency` | Currency code | INR |

See the two example CSVs in [data/sample/](data/sample/).

## Reconciliation controls

| Control | How it is implemented |
| --- | --- |
| Schema validation | Rejects input files missing required columns. |
| Record validation | Trims text fields, parses dates and numbers, flags missing/unparseable required values, invalid sides, non-positive quantities and negative prices. |
| Identifier ambiguity | Detects repeated IDs among valid rows in each source. Duplicate rows are reported rather than arbitrarily paired. |
| Completeness | Checks the union of eligible trade IDs to identify records missing from either source. |
| Field consistency | Compares trade date, account, instrument, side (case-insensitive), currency, quantity and price for unique paired IDs. |
| Numerical tolerance | Accepts quantity and price differences within the respective non-negative absolute tolerance; larger differences are flagged. Defaults: quantity `0.0`, price `0.01`. |
| Traceability | Records source row numbers, differing field names, validation notes, selected prices/quantities/accounts from each side, and run configuration. |

Rows that fail validation are reported separately and excluded from matching. An ID duplicated in either valid input is excluded from matching on both sides; the duplicate exception is the actionable outcome, rather than an additional missing-trade flag for the opposite side.

## Exception engine

The engine assigns discrete statuses based on explicit rules. Each non-matched status identifies a different investigation path.

| Status | Trigger | Investigation focus |
| --- | --- | --- |
| `MATCHED` | Unique valid ID on both sides; compared fields agree within tolerance | No discrepancy under the configured rules |
| `FIELD_MISMATCH` | Paired valid ID with at least one differing field | Review the differing trade fields |
| `MISSING_IN_COUNTERPARTY` | Eligible ID exists only in internal records | Check counterparty record availability |
| `MISSING_IN_INTERNAL` | Eligible ID exists only in counterparty records | Check internal booking or source availability |
| `DUPLICATE_IN_INTERNAL` | Repeated valid ID in the internal file | Review ambiguous internal records |
| `DUPLICATE_IN_COUNTERPARTY` | Repeated valid ID in the counterparty file | Review ambiguous counterparty records |
| `INVALID_RECORD` | Required value is missing/unparseable or a row validation rule fails | Correct source-data issues |

The output is designed to support human review. It does not automatically correct trades, assign severity scores, resolve exceptions, or confirm settlement.

### Reporting and run history

The Streamlit interface presents input counts, match counts, exception counts, match rate and a status chart, with status-filter and CSV-download controls in the run result view. The CLI writes the detailed reconciliation CSV and prints a status summary.

SQLite stores:

- `reconciliation_runs`: run ID, UTC creation time, both input counts, tolerances and JSON status summary.
- `reconciliation_details`: linked detail records with status, trade ID, source row references, field differences, notes and selected values from both files.

The application also displays the ten most recent runs. This is local run traceability, not an immutable audit trail or maker-checker workflow.

## Setup and reproduction

### 1. Clone and install

Requires Python 3.10 or later and Git. Run from the repository root.

```powershell
git clone https://github.com/punitdave1/ReconX-Intelligent-Trade-Reconciliation.git
cd ReconX-Intelligent-Trade-Reconciliation
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip install -e . --no-deps
```

On macOS/Linux, create and activate the environment with `python3 -m venv .venv` and `source .venv/bin/activate`, then run the same two installation commands.

### 2. Launch the dashboard

```powershell
python -m streamlit run app.py
```

Open the local URL provided by Streamlit, upload both CSV files from `data/sample/`, leave the tolerances at their defaults, and select **Run reconciliation**.

### 3. Reproduce the sample with the CLI

```powershell
python -m reconx.cli --internal data/sample/internal_trades.csv --counterparty data/sample/counterparty_trades.csv --output output/reconciliation.csv --quantity-tolerance 0 --price-tolerance 0.01 --database data/reconx.db
```

The CLI should report 10 rows on each side, 8 matched detail records and 3 exceptions. It writes the result to `output/reconciliation.csv` and records the run in `data/reconx.db`.

### 4. Run the tests

```powershell
python -m pytest -q
```

The repository includes tests for an exact match, a price mismatch beyond tolerance, a missing counterparty trade, duplicate internal IDs, invalid quantity, and rejection of a negative tolerance.

## Repository structure

```text
.
├── app.py                       # Streamlit interface
├── data/
│   └── sample/
│       ├── internal_trades.csv
│       └── counterparty_trades.csv
├── src/
│   └── reconx/
│       ├── __init__.py
│       ├── cli.py               # CLI entry point
│       ├── engine.py            # Validation, matching, exception logic
│       └── storage.py           # SQLite run history
├── tests/
│   └── test_engine.py
├── pyproject.toml
├── requirements.txt
├── LICENSE
└── README.md
```

## Scope and known limitations

- Exact trade-ID matching only; no composite/fuzzy matching, partial-fill aggregation or one-to-many matching.
- No market-calendar, settlement-date, FX-conversion or external reference-data validation.
- Missing trade IDs are correctly classified by the engine as `INVALID_RECORD`, but SQLite persistence can fail when a missing identifier is represented as a Pandas nullable value. This is a known persistence edge case.
- The application does not provide authentication, authorization, maker-checker exception resolution, immutable audit logging or regulated production deployment controls.
- It is not connected to any broker, exchange, custodian or employer system and does not execute trades or move money. Its controls and performance have not been independently validated for production.

## Portfolio relevance

ReconX demonstrates how a financial operations problem can be translated into data requirements, explicit reconciliation rules, a reusable Python engine, exception reporting and relational run history. The emphasis is on operational control design and analytics rather than routine manual reconciliation.

Relevant to financial services business analysis, capital markets technology, finance analytics, reconciliation automation and operational transformation.

## License

[MIT License](LICENSE).
