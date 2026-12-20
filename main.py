"""Agentcore entry point."""

from bedrock_agentcore.runtime import BedrockAgentCoreApp

from agent.agent import create_agent
from agent.approval_service import ApprovalService
from agent.approval_store import DynamoDBApprovalStore
from agent.config import load_config
from agent.stores import get_store
from agent.tools import PaymentTools

app = BedrockAgentCoreApp()
settings = load_config()
approval_store = DynamoDBApprovalStore(settings)
payment_store = get_store(settings)
agent = create_agent(settings, payment_store, approval_store)
approval_service = ApprovalService(
    approval_store=approval_store,
    payment_tools=PaymentTools(payment_store),
)


@app.entrypoint
def agent_invocation(payload: dict, context: object) -> dict:
    """Handle a chat invocation or an approved payment execution.

    Args:
        payload: Chat request containing ``prompt``, or approval request
            containing ``approval_request_id``.
        context: AgentCore runtime invocation context.

    Returns:
        The agent response and any pending approval, or the result of an
        approved payment execution.
    """
    approval_request_id = payload.get("approval_request_id")
    if approval_request_id is not None:
        if (
            not isinstance(approval_request_id, str)
            or not approval_request_id.strip()
        ):
            return {
                "error": (
                    "Invalid input: 'approval_request_id' must be "
                    "a non-empty string"
                )
            }
        return approval_service.execute_request(approval_request_id.strip())

    user_message = payload.get("prompt")
    if not isinstance(user_message, str) or not user_message.strip():
        return {"error": "Invalid input: 'prompt' must be a non-empty string"}

    invocation_state: dict = {}
    result = agent(user_message, invocation_state=invocation_state)
    response = {"result": result.message}
    pending_approval = invocation_state.get("pending_approval")
    if pending_approval is not None:
        response["pending_approval"] = pending_approval
    return response



if __name__ == "__main__":
    app.run()
