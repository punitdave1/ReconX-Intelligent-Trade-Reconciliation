# ReconX — Intelligent Trade Reconciliation Engine

ReconX is a portfolio project that compares internal trade records with counterparty trade records, identifies exceptions, produces downloadable reports, and stores reconciliation run history in SQLite.

> **Project scope:** This is an educational/demo application. It is not connected to a broker, exchange, custodian, or employer system. It does not execute trades or move money. Use synthetic or appropriately licensed data only.

## Business problem

Financial operations teams need to compare two independently produced trade files and identify records that agree, are missing, contain field-level discrepancies, or require manual investigation. Manual spreadsheet comparison can be repetitive and difficult to audit.

ReconX demonstrates a repeatable workflow for this problem.

## Features

- CSV upload for internal and counterparty trade files.
- Required-column and row-level data validation.
- Matching by `trade_id`.
- Configurable quantity and price tolerances.
- Exception categories:
  - `MATCHED`
  - `FIELD_MISMATCH`
  - `MISSING_IN_COUNTERPARTY`
  - `MISSING_IN_INTERNAL`
  - `DUPLICATE_IN_INTERNAL`
  - `DUPLICATE_IN_COUNTERPARTY`
  - `INVALID_RECORD`
- Downloadable detail and summary CSV reports.
- SQLite persistence of run metadata and reconciliation details.
- Command-line interface.
- Automated unit tests.

## Architecture

```text
CSV files
   |
   v
Input validation and normalization
   |
   v
Duplicate-ID detection
   |
   v
Trade matching by trade_id
   |
   v
Field comparison + tolerances
   |
   v
Exception classification
   |                  |
   v                  v
Streamlit UI       SQLite history
   |
   v
CSV reports
```

## Data contract

Both CSV files must contain these columns:

| Column | Meaning | Example |
|---|---|---|
| `trade_id` | Unique trade reference | TRD1001 |
| `trade_date` | Trade date | 2026-12-01 |
| `account` | Account identifier | ACC001 |
| `instrument` | Security or contract | RELIANCE |
| `side` | BUY or SELL | BUY |
| `quantity` | Trade quantity | 10 |
| `price` | Trade price | 1450.00 |
| `currency` | Currency code | INR |

ReconX uses `trade_id` as the primary matching key. It does not attempt fuzzy matching. Duplicate trade IDs are flagged instead of arbitrarily pairing records.

## Setup (Windows PowerShell)

### 1. Clone the repository

```powershell
git clone https://github.com/punitdave1/ReconX-Intelligent-Trade-Reconciliation.git
cd ReconX-Intelligent-Trade-Reconciliation
```

### 2. Create and activate a virtual environment

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
```

If PowerShell blocks activation, use:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 3. Install dependencies

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Launch the application

```powershell
streamlit run app.py
```

Streamlit will provide a local browser address. Upload the two sample files from `data/sample/` to test the application.

## Run from the command line

```powershell
python -m reconx.cli --internal data/sample/internal_trades.csv --counterparty data/sample/counterparty_trades.csv --output output/reconciliation.csv --quantity-tolerance 0 --price-tolerance 0.01 --database data/reconx.db
```

If running the CLI from the repository without installing the package, use:

```powershell
$env:PYTHONPATH = "src"
python -m reconx.cli --internal data/sample/internal_trades.csv --counterparty data/sample/counterparty_trades.csv --output output/reconciliation.csv
```

## Run tests

```powershell
pytest -q
```

## Matching and exception logic

1. ReconX checks that all required columns are present.
2. It normalizes text fields and parses dates and numeric values.
3. Rows with missing or invalid required values are classified as `INVALID_RECORD`.
4. Repeated valid trade IDs within either file are classified as duplicates. These IDs are excluded from automatic matching.
5. Remaining unique IDs are compared:
   - Present in both files and within tolerances: `MATCHED`.
   - Present in both but one or more fields differ: `FIELD_MISMATCH`.
   - Only in the internal file: `MISSING_IN_COUNTERPARTY`.
   - Only in the counterparty file: `MISSING_IN_INTERNAL`.
6. The app stores the run and detail rows in SQLite and makes CSV reports available.

Quantity and price tolerances are absolute differences. For example, a price tolerance of `0.01` accepts an absolute price difference of up to 0.01.

## Known limitations

- Matching is based on exact `trade_id`; no composite-key or fuzzy matching.
- No partial-fill aggregation or one-to-many matching.
- No market-calendar or settlement-date validation.
- No FX conversion or currency normalization.
- No authentication, role-based access, or production deployment controls.
- SQLite is suitable for this local demo, not a high-volume multi-user production platform.
- The application is not independently validated for regulated financial operations.

## Suggested next enhancements

- Composite matching rules when trade IDs differ.
- Partial-fill and allocation matching.
- Maker-checker review workflow.
- Configurable field-level tolerances.
- Role-based access and audit trail.
- Database migration and production-grade database.
- Data-quality and operational KPI dashboards.

## Interview explanation

**Short version:**  
"I built ReconX, a Python-based trade reconciliation application. It accepts internal and counterparty trade CSVs, validates the data, matches records using a trade reference, applies configurable quantity and price tolerances, and classifies unmatched or discrepant records into exception categories. I used Pandas for data processing, Streamlit for the interface, SQLite for run history, and pytest for automated tests."

Be clear that this is a self-built portfolio project using sample data. Do not describe it as an employer production system or claim measured business savings unless you have independently measured them.

## Repository structure

```text
ReconX/
├── app.py
├── data/
│   └── sample/
│       ├── internal_trades.csv
│       └── counterparty_trades.csv
├── src/
│   └── reconx/
│       ├── __init__.py
│       ├── cli.py
│       ├── engine.py
│       └── storage.py
├── tests/
│   └── test_engine.py
├── .gitignore
├── pyproject.toml
├── README.md
└── requirements.txt
```

## License

MIT License. See `LICENSE`.
