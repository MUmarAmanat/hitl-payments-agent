"""Execute human-approved payment requests."""

from __future__ import annotations

from typing import Any

from agent.base import ApprovalStore
from agent.tools import PaymentTools

# Only tools that PaymentApprovalHook pauses may run from a stored request.
EXECUTABLE_TOOLS = frozenset({"issue_refund", "apply_credit"})


class ApprovalService:
    """Run approved payment requests once and record the outcome."""

    def __init__(
        self,
        approval_store: ApprovalStore,
        payment_tools: PaymentTools,
    ) -> None:
        """Store the approval storage and payment tools.

        Args:
            approval_store: Storage for finance approval requests.
            payment_tools: Payment tools used to execute approved requests.
        """
        self._approval_store = approval_store
        self._payment_tools = payment_tools

    def execute_request(self, request_id: str) -> dict[str, Any]:
        """Execute one approved request and record the result.

        Args:
            request_id: Finance request to execute.

        Returns:
            ``{"request": record}`` with the final request, or
            ``{"error": message}`` if the request could not be executed.
        """
        request = self._approval_store.claim_execution(request_id)
        if request is None:
            current = self._approval_store.get_request(request_id)
            if current is None:
                return {"error": f"Request {request_id} does not exist."}
            return {
                "error": f"Request {request_id} is {current['status']}, not APPROVED."
            }

        tool_name = request["tool_name"]
        if tool_name not in EXECUTABLE_TOOLS:
            return self._finish(
                request_id,
                status="FAILED",
                error=f"Tool {tool_name!r} is not allowed for approved execution.",
            )

        try:
            tool = getattr(self._payment_tools, tool_name)
            result = tool(**request["tool_input"])
        except Exception as exc:  # noqa: BLE001
            # Any failure must end in FAILED so the request never stays EXECUTING.
            return self._finish(request_id, status="FAILED", error=str(exc))

        if result.get("status") != "success":
            message = result["content"][0].get("text", "Payment tool failed.")
            return self._finish(request_id, status="FAILED", error=message)

        data = result["content"][0]["json"]
        return self._finish(
            request_id,
            status="EXECUTED",
            transaction_id=data["transaction"]["txn_id"],
            result=data,
        )

    def _finish(
        self,
        request_id: str,
        status: str,
        transaction_id: str | None = None,
        result: dict[str, Any] | None = None,
        error: str | None = None,
    ) -> dict[str, Any]:
        """Record the execution outcome and build the response.

        Args:
            request_id: Finance request being finalised.
            status: Either ``EXECUTED`` or ``FAILED``.
            transaction_id: Transaction ID for a successful payment.
            result: Payment tool data for a successful payment.
            error: Error details for a failed payment.

        Returns:
            ``{"request": record}`` or ``{"error": message}``.
        """
        record = self._approval_store.record_execution(
            request_id,
            status=status,
            transaction_id=transaction_id,
            result=result,
            error=error,
        )
        if record is None:
            return {"error": f"Request {request_id} could not be finalised."}
        return {"request": record}
