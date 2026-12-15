"""Agentcore entry point """

from bedrock_agentcore.runtime import BedrockAgentCoreApp

from agent.agent import create_agent
from agent.config import load_config
from agent.stores import get_store

app = BedrockAgentCoreApp()
settings = load_config()
agent = create_agent(settings, get_store(settings))

@app.entrypoint
def agent_invocation(payload: dict, context: object) -> dict:
    """Hanlde an AgentCore invocations

    Args:
        payload: Request data containing a non-empty ``prompt`` string.
        context: AgentCore runtime invocation context.

    Returns:
        The agent response message or an input-validation error.
    """
    user_message = payload.get("prompt")
    if not isinstance(user_message, str) or not user_message.strip():
        return {"error": "Invalid input: 'prompt' must be a non-empty string"}

    result = agent(user_message)
    return {"result": result.message}

if __name__ == "__main__":
    app.run()