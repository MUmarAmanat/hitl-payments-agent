"""Strands tools implemmentation which agent will call"""

from __future__ import annotations

from typing import Any

from strands import tool

from agent.stores import PaymentStore, Record


def _success(data: Record) -> dict[str, Any]:
    """Success status return for our custom return in tool

    Args
        data: Record to return to the agent

    Returns:
        dict: A python dictionary with two keys. First status
        succes. Second, list of a record
    """
    return {"status": "success", "content": [{"json": data}]}


def _error(message: str) -> dict[str, Any]:
    """Error status return for our custom return in tool

    Args
        message: A string containing error message details.

    Returns:
        dict: A python dictionary with two keys. First error
        status, and second, list of a error message
    """
    return {"status": "error", "content": [{"text": message}]}


class PaymentTools:
    """All tools which agent will call later."""

    def __init__(self, store: PaymentStore):
        """Constructor for Payment Tool Class

        Args:
            store: PaymentStore, backend data store from where
                    will read. Local CSV or DynamoDB
        """
        self._store = store

    @tool
    def get_customer(self, customer_id: str) -> dict[str, Any]:
        """This tool return customer information for given id.
        Use this tool when the user asks about a customer's details,
        balance, or current rate plan.

        Args:
            customer_id: Unique customer ID as a string.

        Returns:
            dict: A dictionary of status, and customer information/error message
            details
        """
        customer = self._store.get_customer(customer_id)
        if customer is None:
            return _error(f"Customer {customer_id} doesnt exist")
        return _success(customer)

    @tool
    def get_bill(self, invoice_id: str) -> dict[str, Any]:
        """This tool return bill information for given invoice id.
        Use this tool when the user asks about a invoice amount,
        bill details etc.

        Args:
            invoice_id: Unique invoice id as a string.

        Returns:
            dict: A dictionary of status, and bill information/error message
            details
        """
        bill = self._store.get_bill(invoice_id)
        if bill is None:
            return _error(f"Invoice#{invoice_id} doesnt exist")
        return _success(bill)

    @tool
    def get_rate_plan(self, plan_id: str) -> dict[str, Any]:
        """Get a rate plan information for specific rate plan id.
        Use this tool when user ask about information of a particular
        rate plan, monthly fees, data allowance, voice minutes, etc.

        Args:
            plan_id: Unique plan id as a string.

        Returns:
            dict: A dictionary of status, and a rate plan information/error message
            details
        """
        plan = self._store.get_rate_plan(plan_id)
        if plan is None:
            return _error(f"Rate Plan#{plan_id} doesnt exist")
        return _success(plan)

    @tool
    def issue_refund(self, customer_id: str, amount: float) -> dict[str, Any]:
        """This tool will issue a refund and deduct refunded amount from the
        customer balance. Use this tool when customer ask for refund a specific
        customer and provide the customer Id and refund amount

        Args:
            customer_id: Customer receiving the refund.
            amount: Refund amount, greater than zero.

        Returns:
            A success result containing the refund transaction and new
            balance, or an error result if the refund is invalid.
        """
        if amount <= 0:
            return _error("Refund amount must be greater than zero.")

        customer = self._store.get_customer(customer_id)
        if customer is None:
            return _error(f"Customer {customer_id} does not exist.")

        if amount > customer["balance"]:
            return _error("Refund amount exceeds the customer balance.")

        result = self._store.refund(customer_id, amount)
        if result is None:
            return _error(f"Customer {customer_id} does not exist.")

        return _success(result)

    @tool
    def apply_credit(self, customer_id: str, amount: float) -> dict[str, Any]:
        """Apply credit to a customer's balance. Use this tool when the
        user asks to add credit to a specific customer's account and
        provides the customer ID and amount.

        Args:
            customer_id: Customer receiving the credit.
            amount: Credit amount, greater than zero.

        Returns:
            A success result containing the credit transaction and new
            balance, or an error result if the credit is invalid.
        """
        if amount <= 0:
            return _error("Credit amount must be greater than zero.")

        customer = self._store.get_customer(customer_id)
        if customer is None:
            return _error(f"Customer {customer_id} does not exist.")

        result = self._store.credit(customer_id, amount)
        if result is None:
            return _error(f"Customer {customer_id} does not exist.")

        return _success(result)

    @tool
    def change_plan(self, customer_id: str, plan_id: str) -> dict[str, Any]:
        """Change a customer's rate plan. Use this tool when the user
        asks to move a specific customer to a new plan and provides the
        customer ID and new plan ID.

        Args:
            customer_id: Customer changing plans.
            plan_id: New rate plan ID.

        Returns:
            A success result containing the new plan ID and transaction,
            or an error result if the customer or plan is invalid.
        """
        customer = self._store.get_customer(customer_id)
        if customer is None:
            return _error(f"Customer {customer_id} does not exist.")

        plan = self._store.get_rate_plan(plan_id)
        if plan is None:
            return _error(f"Rate plan {plan_id} does not exist.")

        result = self._store.change_plan(customer_id, plan_id)
        if result is None:
            return _error(f"Customer {customer_id} does not exist.")

        return _success(result)
