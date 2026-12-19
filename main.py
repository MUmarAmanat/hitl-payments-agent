"""Agentcore entry point."""

from bedrock_agentcore.runtime import BedrockAgentCoreApp

from agent.agent import create_agent
from agent.approval_store import DynamoDBApprovalStore
from agent.config import load_config
from agent.stores import get_store

app = BedrockAgentCoreApp()
settings = load_config()
approval_store = DynamoDBApprovalStore(settings)
agent = create_agent(settings, get_store(settings), approval_store)


@app.entrypoint
def agent_invocation(payload: dict, context: object) -> dict:
    """Handle an AgentCore invocation.

    Args:
        payload: Request data containing a non-empty ``prompt`` string.
        context: AgentCore runtime invocation context.

    Returns:
        The agent response message and, when created, pending approval details.
    """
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
