"""Strands agent wiring: model, tools, and system prompt."""

from __future__ import annotations

from strands import Agent
from strands.models import BedrockModel

from agent.approval_store import DynamoDBApprovalStore
from agent.base import ApprovalStore
from agent.config import Settings, load_config
from agent.hooks import PaymentApprovalHook, PIIRedactionHook
from agent.stores import PaymentStore, get_store
from agent.tools import PaymentTools

SYSTEM_PROMPT = """You are a payments support assistant for a telecom company.

You help customers and finance staff with balances, bills, rate plans,
refunds, credits, and plan changes.

Rules:
- Always use the available tools to look up data. Never invent customer,
  bill, rate plan, or transaction details.
- All money amounts are in {currency}.
- Before calling a write tool (issue_refund, apply_credit, change_plan),
  state the action and amount and ask the user to confirm.
- If a tool returns an error status, explain the problem in plain language
  instead of retrying with made-up values.
- Keep answers short and factual.
"""


def create_agent(
    settings: Settings, store: PaymentStore, approval_store: ApprovalStore
) -> Agent:
    """Build the Strands agent with a Bedrock model and payment tools.

    Args:
        settings: Loaded configuration providing the model ID, AWS
            region, and currency.
        store: Payment data backend, either LocalCSVStore or
            DynamoDBStore.
        approval_store: Durable storage for above-threshold payment requests.

    """
    model = BedrockModel(model_id=settings.model_id, region_name=settings.aws_region)

    payment_tools = PaymentTools(store)

    return Agent(
        model=model,
        tools=[
            payment_tools.get_customer,
            payment_tools.get_bill,
            payment_tools.get_rate_plan,
            payment_tools.issue_refund,
            payment_tools.apply_credit,
            payment_tools.change_plan,
        ],
        system_prompt=SYSTEM_PROMPT.format(currency=settings.currency),
        hooks=[
            PIIRedactionHook(),
            PaymentApprovalHook(
                settings.approval_threshold,
                approval_store,
            ),
        ],
    )


def main() -> None:
    """Build the agent offline and print its wiring for verification."""
    settings = load_config()
    approval_store = DynamoDBApprovalStore(settings)
    agent = create_agent(settings, get_store(settings), approval_store)
    print(f"[INFO] Model: {settings.model_id} ({settings.aws_region})")
    print(f"[INFO] Tools: {', '.join(sorted(agent.tool_names))}")


if __name__ == "__main__":
    main()
