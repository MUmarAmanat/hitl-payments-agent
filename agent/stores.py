"""Payment data stores backed by local CSV files or DynamoDB."""

from __future__ import annotations

import csv
from abc import ABC, abstractmethod
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any
from uuid import uuid4

import boto3
from boto3.dynamodb.conditions import Attr

from agent.config import Settings

Record = dict[str, Any]


def _utc_timestamp() -> str:
    """Return the current UTC time as a naive ISO-8601 string."""
    return datetime.now(UTC).replace(tzinfo=None).isoformat(timespec="seconds")


def _new_transaction(
    customer_id: str,
    transaction_type: str,
    amount: float,
    status: str,
    approver: str | None,
) -> Record:
    """Build a transaction record with a unique ID and timestamp."""
    return {
        "txn_id": f"TXN-{uuid4().hex[:12].upper()}",
        "customer_id": customer_id,
        "type": transaction_type,
        "amount": amount,
        "status": status,
        "approver": approver,
        "timestamp": _utc_timestamp(),
    }


def _to_dynamodb(value: Any) -> Any:
    """Convert one record field for a DynamoDB write.

    Called for every field in a record. Float fields such as transaction
    ``amount`` and customer ``balance`` become ``Decimal`` values; all
    other values are returned unchanged.
    """
    if isinstance(value, float):
        return Decimal(str(value))
    return value


def _from_dynamodb(value: Any) -> Any:
    """Convert a DynamoDB ``Decimal`` back to ``int`` or ``float``."""
    if isinstance(value, Decimal):
        if value == value.to_integral_value():
            return int(value)
        return float(value)
    return value


def _normalize_item(item: Record) -> Record:
    """Normalize one DynamoDB item field by field.

    Every field is passed to ``_from_dynamodb``. Only ``Decimal`` values
    are converted, to ``int`` or ``float``; all other values are returned
    unchanged.
    """
    return {key: _from_dynamodb(value) for key, value in item.items()}


def _rate_plan_from_row(row: Record) -> Record:
    """Convert CSV rate-plan fields to their typed values."""
    return {
        **row,
        "monthly_fee": float(row["monthly_fee"]),
        "data_gb": int(row["data_gb"]),
        "minutes": int(row["minutes"]),
    }


class PaymentStore(ABC):
    """Storage contract used by the payment tools."""

    @abstractmethod
    def get_customer(self, customer_id: str) -> Record | None:
        """Return one customer by ID, or ``None`` if not found."""

    @abstractmethod
    def get_bill(self, invoice_id: str) -> Record | None:
        """Return one invoice by ID, or ``None`` if not found."""

    @abstractmethod
    def get_rate_plan(self, plan_id: str) -> Record | None:
        """Return one rate plan by ID, or ``None`` if not found."""

    @abstractmethod
    def get_customer_transactions(self, customer_id: str) -> list[Record]:
        """Return all transactions belonging to one customer."""

    @abstractmethod
    def refund(self, customer_id: str, amount: float) -> Record | None:
        """Deduct a refund from a customer's balance and record it"""

    @abstractmethod
    def add_transaction(
        self,
        customer_id: str,
        type: str,
        amount: float,
        status: str = "completed",
        approver: str | None = None,
    ) -> Record:
        """Append a transaction and return the stored record."""

    @abstractmethod
    def credit(self, customer_id: str, amount: float) -> Record | None:
        """Add credit to a customer's balance and record it.

        Args:
            customer_id: Customer receiving the credit.
            amount: Positive credit amount.

        Returns:
            A dict containing the credit ``transaction`` and
            ``new_balance``, or ``None`` if the customer does not exist.
        """

    @abstractmethod
    def change_plan(self, customer_id: str, plan_id: str) -> Record | None:
        """Change a customer's rate plan and record it.

        Args:
            customer_id: Customer changing plans.
            plan_id: New rate plan ID.

        Returns:
            A dict containing the new ``plan_id`` and the
            ``transaction``, or ``None`` if the customer does not exist.
        """


class LocalCSVStore(PaymentStore):
    """Payment store that reads and writes the synthetic CSV files."""

    def __init__(self, data_dir: Path) -> None:
        """Point the store at a directory containing the four CSV files."""
        self._data_dir = Path(data_dir)
        self._customers_path = self._data_dir / "customers.csv"
        self._rate_plans_path = self._data_dir / "rate_plans.csv"
        self._billing_path = self._data_dir / "billing.csv"
        self._transactions_path = self._data_dir / "transactions.csv"

    def _read(self, path: Path) -> list[Record]:
        """Read a CSV file into a list of dictionaries."""
        with path.open(newline="", encoding="utf-8") as handle:
            return list(csv.DictReader(handle))

    def _write(self, path: Path, rows: list[Record]) -> None:
        """Write dictionaries back to a CSV file with its header."""
        if not rows:
            return
        with path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)

    def get_customer(self, customer_id: str) -> Record | None:
        """Return one customer by ID, or ``None`` if not found."""
        for row in self._read(self._customers_path):
            if row["customer_id"] == customer_id:
                return {**row, "balance": float(row["balance"])}
        return None

    def get_bill(self, invoice_id: str) -> Record | None:
        """Return one invoice by ID, or ``None`` if not found."""
        for row in self._read(self._billing_path):
            if row["invoice_id"] == invoice_id:
                return {**row, "amount": float(row["amount"])}
        return None

    def get_rate_plan(self, plan_id: str) -> Record | None:
        """Return one rate plan by ID, or ``None`` if not found."""
        with self._rate_plans_path.open(newline="", encoding="utf-8") as handle:
            for row in csv.DictReader(handle):
                if row["plan_id"] == plan_id:
                    return _rate_plan_from_row(row)
        return None

    def get_customer_transactions(self, customer_id: str) -> list[Record]:
        """Return all transactions belonging to one customer."""
        return [
            {**row, "amount": float(row["amount"])}
            for row in self._read(self._transactions_path)
            if row["customer_id"] == customer_id
        ]

    def add_transaction(
        self,
        customer_id: str,
        type: str,
        amount: float,
        status: str = "completed",
        approver: str | None = None,
    ) -> Record:
        """Append a transaction to the CSV and return the record."""
        record = _new_transaction(customer_id, type, amount, status, approver)
        rows = self._read(self._transactions_path)
        rows.append(record)
        self._write(self._transactions_path, rows)
        return record

    def refund(self, customer_id: str, amount: float) -> Record | None:
        """Deduct a refund from the customer balance and record it.

        Args:
            customer_id: Customer whose balance is refunded.
            amount: Positive refund amount.

        Returns:
            A dict containing the refund ``transaction`` and
            ``new_balance``, or ``None`` if the customer does not exist.
        """
        customer = self.get_customer(customer_id)
        if customer is None:
            return None

        new_balance = round(customer["balance"] - amount, 2)
        rows = self._read(self._customers_path)
        for row in rows:
            if row["customer_id"] == customer_id:
                row["balance"] = f"{new_balance:.2f}"
                break
        self._write(self._customers_path, rows)

        transaction = self.add_transaction(
            customer_id=customer_id, type="refund", amount=amount
        )
        return {"transaction": transaction, "new_balance": new_balance}

    def credit(self, customer_id: str, amount: float) -> Record | None:
        """Add credit to the customer balance and record it.

        Args:
            customer_id: Customer receiving the credit.
            amount: Positive credit amount.

        Returns:
            A dict containing the credit ``transaction`` and
            ``new_balance``, or ``None`` if the customer does not exist.
        """
        customer = self.get_customer(customer_id)
        if customer is None:
            return None

        new_balance = round(customer["balance"] + amount, 2)
        rows = self._read(self._customers_path)
        for row in rows:
            if row["customer_id"] == customer_id:
                row["balance"] = f"{new_balance:.2f}"
                break
        self._write(self._customers_path, rows)

        transaction = self.add_transaction(
            customer_id=customer_id,
            type="credit",
            amount=amount,
        )
        return {"transaction": transaction, "new_balance": new_balance}

    def change_plan(self, customer_id: str, plan_id: str) -> Record | None:
        """Change a customer's rate plan and record it.

        Args:
            customer_id: Customer changing plans.
            plan_id: New rate plan ID.

        Returns:
            A dict containing the new ``plan_id`` and the
            ``transaction``, or ``None`` if the customer does not exist.
        """
        customer = self.get_customer(customer_id)
        if customer is None:
            return None

        rows = self._read(self._customers_path)
        for row in rows:
            if row["customer_id"] == customer_id:
                row["plan_id"] = plan_id
                break
        self._write(self._customers_path, rows)

        transaction = self.add_transaction(
            customer_id=customer_id,
            type="plan_change",
            amount=0.0,
        )
        return {"plan_id": plan_id, "transaction": transaction}


class DynamoDBStore(PaymentStore):
    """Payment store backed by the four DynamoDB payment tables."""

    def __init__(
        self,
        settings: Settings,
        dynamodb_resource: Any | None = None,
    ) -> None:
        """Create table handles from settings and an optional boto3 resource."""
        self._dynamodb = dynamodb_resource or boto3.resource(
            "dynamodb", region_name=settings.aws_region
        )
        self._customers = self._dynamodb.Table(settings.ddb_customers_table)
        self._rate_plans = self._dynamodb.Table(settings.ddb_rate_plans_table)
        self._billing = self._dynamodb.Table(settings.ddb_billing_table)
        self._transactions = self._dynamodb.Table(settings.ddb_transactions_table)

    def get_customer(self, customer_id: str) -> Record | None:
        """Return one customer by ID, or ``None`` if not found."""
        response = self._customers.get_item(Key={"customer_id": customer_id})
        item = response.get("Item")
        return _normalize_item(item) if item else None

    def get_bill(self, invoice_id: str) -> Record | None:
        """Return one invoice by ID, or ``None`` if not found."""
        response = self._billing.get_item(Key={"invoice_id": invoice_id})
        item = response.get("Item")
        return _normalize_item(item) if item else None

    def get_rate_plan(self, plan_id: str) -> Record | None:
        """Return one rate plan by ID, or ``None`` if not found."""
        response = self._rate_plans.get_item(Key={"plan_id": plan_id})
        item = response.get("Item")
        return _normalize_item(item) if item else None

    def get_customer_transactions(self, customer_id: str) -> list[Record]:
        """Return all transactions belonging to one customer."""
        response = self._transactions.scan(
            FilterExpression=Attr("customer_id").eq(customer_id)
        )
        return [_normalize_item(item) for item in response.get("Items", [])]

    def add_transaction(
        self,
        customer_id: str,
        type: str,
        amount: float,
        status: str = "completed",
        approver: str | None = None,
    ) -> Record:
        """Write a transaction to DynamoDB and return the record."""
        record = _new_transaction(customer_id, type, amount, status, approver)
        item = {key: _to_dynamodb(value) for key, value in record.items()}
        self._transactions.put_item(Item=item)
        return record

    def refund(self, customer_id: str, amount: float) -> Record | None:
        """Deduct a refund from the customer balance and record it.

        Args:
            customer_id: Customer whose balance is refunded.
            amount: Positive refund amount.

        Returns:
            A dict containing the refund ``transaction`` and
            ``new_balance``, or ``None`` if the customer does not exist.
        """
        response = self._customers.update_item(
            Key={"customer_id": customer_id},
            UpdateExpression="SET balance = balance - :amount",
            ConditionExpression=Attr("customer_id").exists(),
            ExpressionAttributeValues={":amount": Decimal(str(amount))},
            ReturnValues="ALL_NEW",
        )
        customer = _normalize_item(response["Attributes"])
        transaction = self.add_transaction(
            customer_id=customer_id,
            type="refund",
            amount=amount,
        )
        return {"transaction": transaction, "new_balance": customer["balance"]}

    def credit(self, customer_id: str, amount: float) -> Record | None:
        """Add credit to the customer balance and record it.

        Args:
            customer_id: Customer receiving the credit.
            amount: Positive credit amount.

        Returns:
            A dict containing the credit ``transaction`` and
            ``new_balance``, or ``None`` if the customer does not exist.
        """
        response = self._customers.update_item(
            Key={"customer_id": customer_id},
            UpdateExpression="SET balance = balance + :amount",
            ConditionExpression=Attr("customer_id").exists(),
            ExpressionAttributeValues={":amount": Decimal(str(amount))},
            ReturnValues="ALL_NEW",
        )
        customer = _normalize_item(response["Attributes"])
        transaction = self.add_transaction(
            customer_id=customer_id,
            type="credit",
            amount=amount,
        )
        return {
            "transaction": transaction,
            "new_balance": customer["balance"],
        }

    def change_plan(self, customer_id: str, plan_id: str) -> Record | None:
        """Change a customer's rate plan and record it.

        Args:
            customer_id: Customer changing plans.
            plan_id: New rate plan ID.

        Returns:
            A dict containing the new ``plan_id`` and the
            ``transaction``, or ``None`` if the customer does not exist.
        """
        response = self._customers.update_item(
            Key={"customer_id": customer_id},
            UpdateExpression="SET plan_id = :plan_id",
            ConditionExpression=Attr("customer_id").exists(),
            ExpressionAttributeValues={":plan_id": plan_id},
            ReturnValues="ALL_NEW",
        )
        customer = _normalize_item(response["Attributes"])
        transaction = self.add_transaction(
            customer_id=customer_id,
            type="plan_change",
            amount=0.0,
        )
        return {
            "plan_id": customer["plan_id"],
            "transaction": transaction,
        }


def get_store(settings: Settings) -> PaymentStore:
    """Create the payment store selected by ``settings.storage_backend``."""
    if settings.storage_backend == "local":
        return LocalCSVStore(settings.data_dir)
    if settings.storage_backend == "dynamodb":
        return DynamoDBStore(settings)
    raise ValueError(f"Unsupported storage backend: {settings.storage_backend!r}")
