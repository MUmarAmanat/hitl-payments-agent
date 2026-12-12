"""Seed the DynamoDB payment tables from the synthetic CSV files.

Reads the four CSVs in the configured data directory and writes them to
the DynamoDB tables named in ``Settings``. Safe to re-run: ``put_item``
overwrites items that share a primary key.

Usage:
    uv run python -m scripts.seed_dynamodb [--dry-run]
"""

from __future__ import annotations

import argparse
import csv
from collections.abc import Callable
from decimal import Decimal
from pathlib import Path
from typing import Any

import boto3

from agent.config import load_config
from agent.stores import Record

RowConverter = Callable[[dict[str, str]], Record]


def _convert_customer(row: dict[str, str]) -> Record:
    """Convert a customers.csv row, typing the balance as Decimal."""
    return {**row, "balance": Decimal(row["balance"])}


def _convert_rate_plan(row: dict[str, str]) -> Record:
    """Convert a rate_plans.csv row with numeric plan fields."""
    return {
        **row,
        "monthly_fee": Decimal(row["monthly_fee"]),
        "data_gb": int(row["data_gb"]),
        "minutes": int(row["minutes"]),
    }


def _convert_bill(row: dict[str, str]) -> Record:
    """Convert a billing.csv row, typing the amount as Decimal."""
    return {**row, "amount": Decimal(row["amount"])}


def _convert_transaction(row: dict[str, str]) -> Record:
    """Convert a transactions.csv row, typing the amount as Decimal."""
    return {**row, "amount": Decimal(row["amount"])}


def seed_table(
    table: Any | None,
    csv_path: Path,
    convert: RowConverter,
    dry_run: bool = False,
) -> int:
    """Read one CSV and write its rows to one DynamoDB table.

    Rows are converted with ``convert`` then sent through
    ``batch_writer``, which batches requests and retries unprocessed
    items. In dry-run mode no table is needed and nothing is written.

    Args:
        table: boto3 DynamoDB Table resource, or ``None`` in dry-run.
        csv_path: Path to the source CSV file.
        convert: Function mapping a raw CSV row to a typed item.
        dry_run: Parse and convert rows without writing to DynamoDB.

    Returns:
        Number of rows read from the CSV file.
    """
    with csv_path.open(newline="", encoding="utf-8") as handle:
        items = [convert(row) for row in csv.DictReader(handle)]

    if dry_run:
        return len(items)

    with table.batch_writer() as batch:
        for item in items:
            batch.put_item(Item=item)
    return len(items)


def main() -> None:
    """Seed all four payment tables from the configured data directory."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="parse and convert rows without writing to DynamoDB",
    )
    args = parser.parse_args()

    settings = load_config()
    dynamodb = (
        None
        if args.dry_run
        else boto3.resource("dynamodb", region_name=settings.aws_region)
    )
    specs = (
        ("customers.csv", settings.ddb_customers_table, _convert_customer),
        ("rate_plans.csv", settings.ddb_rate_plans_table, _convert_rate_plan),
        ("billing.csv", settings.ddb_billing_table, _convert_bill),
        (
            "transactions.csv",
            settings.ddb_transactions_table,
            _convert_transaction,
        ),
    )

    for filename, table_name, convert in specs:
        table = dynamodb.Table(table_name) if dynamodb is not None else None
        count = seed_table(
            table,
            settings.data_dir / filename,
            convert,
            dry_run=args.dry_run,
        )
        prefix = "[dry-run] " if args.dry_run else ""
        print(f"{prefix}{filename}: {count} rows -> {table_name}")


if __name__ == "__main__":
    main()
