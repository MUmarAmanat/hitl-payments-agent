"""Storage contract for human payment-approval requests."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

ApprovalRecord = dict[str, Any]


class ApprovalStore(ABC):
    """Define the storage operations required for payment approvals."""

    @abstractmethod
    def create_request(
        self,
        customer_id: str,
        tool_name: str,
        tool_input: dict[str, Any],
        amount: float,
    ) -> ApprovalRecord:
        """Create and return a pending approval request."""
        ...

    @abstractmethod
    def get_request(self, request_id: str) -> ApprovalRecord | None:
        """Return one approval request, or None if it does not exist."""
        ...

    @abstractmethod
    def list_pending_requests(self) -> list[ApprovalRecord]:
        """Return all approval requests waiting for a decision."""
        ...

    @abstractmethod
    def record_decision(
        self,
        request_id: str,
        decision: str,
        approver: str,
        reason: str | None = None,
    ) -> ApprovalRecord | None:
        """Record an approval or rejection and return the updated request."""
        ...

    @abstractmethod
    def record_execution(
        self,
        request_id: str,
        status: str,
        transaction_id: str | None = None,
        result: dict[str, Any] | None = None,
        error: str | None = None,
    ) -> ApprovalRecord | None:
        """Record the payment execution outcome.

        Args:
            request_id: Request whose approved payment was executed.
            status: Final execution status, either ``EXECUTED`` or ``FAILED``.
            transaction_id: Financial transaction ID, when one was created.
            result: Stored tool result for a successful execution.
        """
        ...

    @abstractmethod
    def claim_execution(self, request_id: str) -> ApprovalRecord | None:
        """Move an approved request to EXECUTING so only one caller runs it.

        Args:
            request_id: Request to claim for execution.

        Returns:
            The updated request, or None if it was not APPROVED.
        """
        ...
