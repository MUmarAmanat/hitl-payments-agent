"""DynamoDB persistence for finance approval requests."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from uuid import uuid4

import boto3
from boto3.dynamodb.conditions import Attr
from botocore.exceptions import ClientError

from agent.base import ApprovalRecord, ApprovalStore
from agent.config import Settings


def _utc_timestamp() -> str:
    """Return the current UTC time as an ISO-8601 string."""
    return datetime.now(UTC).replace(tzinfo=None).isoformat(timespec="seconds")


def _to_dynamodb(value: Any) -> Any:
    """Recursively convert Python values into DynamoDB-safe values."""
    if isinstance(value, float):
        return Decimal(str(value))
    if isinstance(value, dict):
        return {key: _to_dynamodb(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_to_dynamodb(item) for item in value]
    return value


def _from_dynamodb(value: Any) -> Any:
    """Recursively convert DynamoDB values into Python values."""
    if isinstance(value, Decimal):
        if value == value.to_integral_value():
            return int(value)
        return float(value)
    if isinstance(value, dict):
        return {key: _from_dynamodb(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_from_dynamodb(item) for item in value]
    return value


class DynamoDBApprovalStore(ApprovalStore):
    """Persist finance approval requests in DynamoDB."""

    def __init__(
        self,
        settings: Settings,
        dynamodb_resource: Any | None = None,
    ) -> None:
        """Create the DynamoDB table handle.

        Args:
            settings: Application settings containing the AWS region, table
                name, and currency.
            dynamodb_resource: Optional existing boto3 DynamoDB resource.
        """
        dynamodb = dynamodb_resource or boto3.resource(
            "dynamodb", region_name=settings.aws_region
        )
        self._table = dynamodb.Table(settings.ddb_finance_requests_table)
        self._currency = settings.currency

    def create_request(
        self,
        customer_id: str,
        tool_name: str,
        tool_input: dict[str, Any],
        amount: float,
    ) -> ApprovalRecord:
        """Create and store a pending finance request.

        Args:
            customer_id: Customer associated with the payment request.
            tool_name: Payment tool to execute after approval.
            tool_input: Original arguments for the payment tool.
            amount: Payment amount used for the approval decision.

        Returns:
            The stored pending request, including its generated request ID.
        """
        now = _utc_timestamp()
        request: ApprovalRecord = {
            "request_id": f"REQ-{uuid4().hex[:12].upper()}",
            "customer_id": customer_id,
            "tool_name": tool_name,
            "tool_input": tool_input,
            "amount": amount,
            "currency": self._currency,
            "status": "PENDING",
            "created_at": now,
            "updated_at": now,
        }
        self._table.put_item(
            Item=_to_dynamodb(request),
            ConditionExpression="attribute_not_exists(request_id)",
        )
        return request

    def get_request(self, request_id: str) -> ApprovalRecord | None:
        """Return one finance request, or None if it does not exist.

        Args:
            request_id: Unique finance request identifier.
        """
        response = self._table.get_item(
            Key={"request_id": request_id},
            ConsistentRead=True,
        )
        item = response.get("Item")
        return _from_dynamodb(item) if item else None

    def list_pending_requests(self) -> list[ApprovalRecord]:
        """Return pending finance requests, oldest first."""
        response = self._table.scan(
            FilterExpression=Attr("status").eq("PENDING"),
            ConsistentRead=True,
        )
        requests = [_from_dynamodb(item) for item in response.get("Items", [])]
        return sorted(requests, key=lambda request: request["created_at"])

    def record_decision(
        self,
        request_id: str,
        decision: str,
        approver: str,
        reason: str | None = None,
    ) -> ApprovalRecord | None:
        """Record an approval or rejection if the request is still pending.

        Args:
            request_id: Unique finance request identifier.
            decision: Either ``APPROVED`` or ``REJECTED``.
            approver: Name of the person making the decision.
            reason: Optional explanation, mainly used for rejections.

        Returns:
            The updated request, or None if it was not pending.

        Raises:
            ValueError: If the decision is not supported.
        """
        if decision not in {"APPROVED", "REJECTED"}:
            raise ValueError(f"Unsupported approval decision: {decision!r}")

        now = _utc_timestamp()
        try:
            response = self._table.update_item(
                Key={"request_id": request_id},
                UpdateExpression=(
                    "SET #status = :status, approver = :approver, "
                    "reason = :reason, decided_at = :decided_at, "
                    "updated_at = :updated_at"
                ),
                ConditionExpression=Attr("status").eq("PENDING"),
                ExpressionAttributeNames={"#status": "status"},
                ExpressionAttributeValues={
                    ":status": decision,
                    ":approver": approver,
                    ":reason": reason,
                    ":decided_at": now,
                    ":updated_at": now,
                },
                ReturnValues="ALL_NEW",
            )
        except ClientError as exc:
            error_code = exc.response.get("Error", {}).get("Code")
            if error_code == "ConditionalCheckFailedException":
                return None
            raise

        return _from_dynamodb(response["Attributes"])

    def claim_execution(self, request_id: str) -> ApprovalRecord | None:
        """Claim an approved request for execution.

        A conditional update moves the status from APPROVED to EXECUTING,
        so two callers cannot execute the same payment twice.

        Args:
            request_id: Unique finance request identifier.

        Returns:
            The updated request, or None if it was not approved.
        """
        try:
            response = self._table.update_item(
                Key={"request_id": request_id},
                UpdateExpression="SET #status = :status, updated_at = :updated_at",
                ConditionExpression=Attr("status").eq("APPROVED"),
                ExpressionAttributeNames={"#status": "status"},
                ExpressionAttributeValues={
                    ":status": "EXECUTING",
                    ":updated_at": _utc_timestamp(),
                },
                ReturnValues="ALL_NEW",
            )
        except ClientError as exc:
            error_code = exc.response.get("Error", {}).get("Code")
            if error_code == "ConditionalCheckFailedException":
                return None
            raise

        return _from_dynamodb(response["Attributes"])

    def record_execution(
        self,
        request_id: str,
        status: str,
        transaction_id: str | None = None,
        result: dict[str, Any] | None = None,
        error: str | None = None,
    ) -> ApprovalRecord | None:
        """Record the outcome of an approved payment execution.

        Args:
            request_id: Unique finance request identifier.
            status: Either ``EXECUTED`` or ``FAILED``.
            transaction_id: Financial transaction ID, when one was created.
            result: Payment tool result for a successful execution.
            error: Error details for a failed execution.
            

        Returns:
            The updated request, or None if it was not executing.

        Raises:
            ValueError: If the execution status is not supported.
        """
        if status not in {"EXECUTED", "FAILED"}:
            raise ValueError(f"Unsupported execution status: {status!r}")

        now = _utc_timestamp()
        values = _to_dynamodb(
            {
                ":status": status,
                ":transaction_id": transaction_id,
                ":result": result,
                ":error": error,
                ":executed_at": now,
                ":updated_at": now,
            }
        )
        try:
            response = self._table.update_item(
                Key={"request_id": request_id},
                UpdateExpression=(
                    "SET #status = :status, "
                    "transaction_id = :transaction_id, "
                    "execution_result = :result, "
                    "execution_error = :error, "
                    "executed_at = :executed_at, "
                    "updated_at = :updated_at"
                ),
                ConditionExpression=Attr("status").eq("EXECUTING"),
                ExpressionAttributeNames={"#status": "status"},
                ExpressionAttributeValues=values,
                ReturnValues="ALL_NEW",
            )
        except ClientError as exc:
            error_code = exc.response.get("Error", {}).get("Code")
            if error_code == "ConditionalCheckFailedException":
                return None
            raise

        return _from_dynamodb(response["Attributes"])
