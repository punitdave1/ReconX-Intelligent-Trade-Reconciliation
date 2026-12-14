import argparse
from pathlib import Path

from reconx.engine import reconcile
from reconx.storage import save_run


def main():
    parser = argparse.ArgumentParser(description="Reconcile internal and counterparty trade CSV files.")
    parser.add_argument("--internal", required=True, help="Path to internal trades CSV")
    parser.add_argument("--counterparty", required=True, help="Path to counterparty trades CSV")
    parser.add_argument("--output", default="reconciliation_output.csv", help="Output detail CSV")
    parser.add_argument("--quantity-tolerance", type=float, default=0.0)
    parser.add_argument("--price-tolerance", type=float, default=0.01)
    parser.add_argument("--database", default="reconx.db", help="SQLite database path")
    args = parser.parse_args()

    result = reconcile(
        args.internal, args.counterparty,
        quantity_tolerance=args.quantity_tolerance,
        price_tolerance=args.price_tolerance,
    )
    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    result.details.to_csv(args.output, index=False)
    run_id = save_run(args.database, result, args.quantity_tolerance, args.price_tolerance)

    print(f"Run ID: {run_id}")
    print(f"Internal rows: {result.internal_count}")
    print(f"Counterparty rows: {result.counterparty_count}")
    print("\nSummary:")
    print(result.summary.to_string(index=False))
    print(f"\nDetails saved to: {args.output}")


if __name__ == "__main__":
    main()
