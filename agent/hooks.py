"""Hooks for PII redaction, payment approval, and audit"""

from __future__ import annotations

import re
from typing import Any

from strands.hooks import (
    AfterModelCallEvent,
    AfterToolCallEvent,
    BeforeInvocationEvent,
    BeforeToolCallEvent,
    HookRegistry,
)

from agent.base import ApprovalStore

EMAIL_PATTERN = re.compile(
    r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b",
    re.IGNORECASE,
)
EMIRATES_ID_PATTERN = re.compile(r"\b\d{3}[- ]?\d{4}[- ]?\d{7}[- ]?\d\b")
MSISDN_PATTERN = re.compile(r"(?<!\w)(?:\+|00)(?:[\s-]?\d){7,14}(?!\w)")

EMAIL_REDACTION = "[REDACTED_EMAIL]"
EMIRATES_ID_REDACTION = "[REDACTED_EMIRATES_ID]"
MSISDN_REDACTION = "[REDACTED_MSISDN]"


def redact_text(text: str) -> str:
    """replace PII with redacted one

    Becuase of regex Emirates IDs are processed first so their numeric sections are not
    partially matched as phone numbers.

     Args:
        text: Text that may contain an email address, MSISDN, or Emirates ID.
    """
    text = EMIRATES_ID_PATTERN.sub(EMIRATES_ID_REDACTION, text)
    text = EMAIL_PATTERN.sub(EMAIL_REDACTION, text)
    return MSISDN_PATTERN.sub(MSISDN_REDACTION, text)


def redact_value(value: Any) -> Any:
    """Recursively redact string values in nested data.

    Dictionary keys are left unchanged so the structure remains compatible
    with Strands messages and tool results.

    Args:
        value: A string, dictionary, list, tuple, or other value to process.

    Returns:
        A redacted copy with the same container types. Non-string values are
        returned unchanged.
    """
    if isinstance(value, str):
        return redact_text(value)
    if isinstance(value, dict):
        return {key: redact_value(item) for key, item in value.items()}
    if isinstance(value, list):
        return [redact_value(item) for item in value]
    if isinstance(value, tuple):
        return tuple(redact_value(item) for item in value)
    return value


class PIIRedactionHook:
    """Redact support PII at strands lifecycle boundaries"""

    def register_hooks(self, registry: HookRegistry, **kwargs: Any) -> None:
        """Register callback for input, tool results, and model response

        Args:
            registry: Strands registry used to subscribe to hookl events
            kwargs: Additional registration options supplied by Strands
        """
        registry.add_callback(BeforeInvocationEvent, self.redact_input)
        registry.add_callback(AfterToolCallEvent, self.redact_tool_result)
        registry.add_callback(AfterModelCallEvent, self.redact_model_response)

    def redact_input(self, event: BeforeInvocationEvent) -> None:
        """Redact PII from input messages before model processing.

        Args:
            event: Invocation event whose messages can be replaced.
        """
        if event.messages is not None:
            event.messages = redact_value(event.messages)

    def redact_tool_result(self, event: AfterToolCallEvent) -> None:
        """Redact PII from a tool result before model processing.

        Args:
            event: Completed tool-call event containing a writable result.
        """
        event.result = redact_value(event.result)

    def redact_model_response(self, event: AfterModelCallEvent) -> None:
        """Redact PII from model response text.

        Tool-use arguments and other non-text content are left unchanged.

        Args:
            event: Completed model-call event containing the response message.
        """
        if event.stop_response is None:
            return

        content = event.stop_response.message.get("content", [])
        for block in content:
            if "text" in block:
                block["text"] = redact_text(block["text"])


class PaymentApprovalHook:
    """Intercept payment tool calls before execution.

    Payments at or below the configured threshold proceed automatically.
    Payments above it are paused and require explicit human approval
    (human-in-the-loop) before the tool is allowed to run.
    """

    def __init__(
        self,
        threshold: float,
        approval_store: ApprovalStore,
    ) -> None:
        """Store the payment threshold and approval request store.

        Args:
            threshold: Maximum payment amount allowed without approval.
            approval_store: Storage used to create durable approval requests.
        """
        self._threshold = threshold
        self._approval_store = approval_store

    def register_hooks(self, registry: HookRegistry, **kwargs: Any) -> None:
        """Register the payment check before tool execution.

        Args:
            registry: Strands registry used to subscribe to hook events.
            kwargs: Additional registration options supplied by Strands.
        """
        registry.add_callback(BeforeToolCallEvent, self.check_payment)

    def check_payment(self, event: BeforeToolCallEvent) -> None:
        """Create a pending request for payments above the threshold.

        Args:
            event: Tool-call event containing the tool name, input arguments,
                and invocation state.
        """
        tool_name = event.tool_use["name"]
        if tool_name not in ["issue_refund", "apply_credit"]:
            return

        tool_input = event.tool_use["input"]
        amount = tool_input.get("amount")
        if not isinstance(amount, (int, float)):
            return

        if amount <= self._threshold:
            return

        customer_id = tool_input.get("customer_id")
        if not isinstance(customer_id, str) or not customer_id:
            event.cancel_tool = (
                "The payment cannot be submitted for approval without "
                "a valid customer_id."
            )
            return

        request = self._approval_store.create_request(
            customer_id=customer_id,
            tool_name=tool_name,
            tool_input=dict(tool_input),
            amount=float(amount),
        )
        event.invocation_state["pending_approval"] = {
            "request_id": request["request_id"],
            "status": request["status"],
            "amount": request["amount"],
            "currency": request["currency"],
        }
        event.cancel_tool = (
            f"Payment amount {amount} exceeds the approval threshold of "
            f"{self._threshold}. Approval request "
            f"{request['request_id']} is pending. "
            "The payment was not executed; do not retry it."
        )
