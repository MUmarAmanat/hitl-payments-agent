"""Local Streamlit UI: chat with the agent and approve finance requests."""

from __future__ import annotations

import json
import uuid
from typing import Any

import boto3
import streamlit as st
from botocore.exceptions import BotoCoreError, ClientError
from dotenv import dotenv_values

from agent.approval_store import DynamoDBApprovalStore
from agent.base import ApprovalRecord
from agent.config import load_config

FINAL_STATUSES = {"EXECUTED", "FAILED", "REJECTED"}


@st.cache_resource
def get_clients() -> tuple[Any, DynamoDBApprovalStore, str]:
    """Build the demo-user AWS clients once per app process.

    Returns:
        The AgentCore client, the approval store, and the runtime ARN.
    """
    env = dotenv_values(".env")
    session = boto3.Session(
        aws_access_key_id=env["DEMO_AWS_ACCESS_KEY_ID"],
        aws_secret_access_key=env["DEMO_AWS_SECRET_ACCESS_KEY"],
        region_name=env["DEMO_AWS_REGION"],
    )
    store = DynamoDBApprovalStore(
        load_config(), dynamodb_resource=session.resource("dynamodb")
    )
    return session.client("bedrock-agentcore"), store, env["AGENT_RUNTIME_ARN"]


def invoke_runtime(payload: dict[str, Any]) -> dict[str, Any]:
    """Invoke the agent runtime through its DEFAULT endpoint.

    Args:
        payload: ``{"prompt": ...}`` for chat or
            ``{"approval_request_id": ...}`` to execute an approved request.

    Returns:
        The runtime response, or ``{"error": message}`` if the call failed.
    """
    client, _, runtime_arn = get_clients()
    try:
        response = client.invoke_agent_runtime(
            agentRuntimeArn=runtime_arn,
            qualifier="DEFAULT",
            runtimeSessionId=st.session_state.session_id,
            payload=json.dumps(payload).encode(),
        )
        return json.loads(response["response"].read())
    except (BotoCoreError, ClientError) as exc:
        return {"error": str(exc)}


def reply_text(response: dict[str, Any]) -> str:
    """Extract the assistant's text from a chat response.

    Args:
        response: Runtime response for a chat invocation.
    """
    if "error" in response:
        return f"⚠️ {response['error']}"
    content = response.get("result", {}).get("content", [])
    text = "\n".join(block["text"] for block in content if "text" in block)
    return text or "(no reply)"


def outcome_text(request_id: str, request: ApprovalRecord | None) -> str:
    """Describe the final state of a finance request for the chat.

    Args:
        request_id: Finance request identifier.
        request: Final request record, or None if it no longer exists.
    """
    if request is None:
        return f"⚠️ {request_id} could not be found."
    approver = request.get("approver", "the approver")
    if request["status"] == "EXECUTED":
        return (
            f"✅ {request_id} was approved by {approver} and executed. "
            f"Transaction: {request.get('transaction_id')}."
        )
    if request["status"] == "REJECTED":
        return f"❌ {request_id} was rejected by {approver}: {request.get('reason')}"
    return (
        f"⚠️ {request_id} was approved but the payment failed: "
        f"{request.get('execution_error')}"
    )


def init_state() -> None:
    """Create per-tab state that survives Streamlit reruns."""
    st.session_state.setdefault("session_id", str(uuid.uuid4()))
    st.session_state.setdefault("messages", [])
    st.session_state.setdefault("pending", None)


@st.fragment(run_every="5s")
def watch_pending() -> None:
    """Poll the pending request and post its outcome to the chat."""
    pending = st.session_state.pending
    if pending is None:
        return

    _, store, _ = get_clients()
    request_id = pending["request_id"]
    request = store.get_request(request_id)
    if request is not None and request["status"] not in FINAL_STATUSES:
        st.info(
            f"⏳ {request_id} ({pending['amount']} {pending['currency']}) is "
            f"{request['status']}. Waiting for the approver..."
        )
        return

    st.session_state.messages.append(
        {"role": "assistant", "content": outcome_text(request_id, request)}
    )
    st.session_state.pending = None
    st.rerun()


def render_chat() -> None:
    """Draw the chat history, the pending notice and the input box."""
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    if st.session_state.pending is not None:
        watch_pending()

    prompt = st.chat_input("Ask about a customer, bill, refund or credit")
    if not prompt:
        return

    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.spinner("Agent is thinking..."):
        response = invoke_runtime({"prompt": prompt})
    st.session_state.messages.append(
        {"role": "assistant", "content": reply_text(response)}
    )
    if "pending_approval" in response:
        st.session_state.pending = response["pending_approval"]
    st.rerun()


def approve(store: DynamoDBApprovalStore, request_id: str, approver: str) -> None:
    """Approve a request and execute it in the runtime.

    Args:
        store: Finance request store.
        request_id: Request to approve.
        approver: Name recorded as the decision maker.
    """
    if store.record_decision(request_id, "APPROVED", approver) is None:
        st.warning(f"{request_id} was already decided.")
        return

    with st.spinner("Executing payment..."):
        result = invoke_runtime({"approval_request_id": request_id})

    if "error" in result:
        st.error(result["error"])
    elif result["request"]["status"] == "EXECUTED":
        st.success(f"{request_id} executed: {result['request']['transaction_id']}")
    else:
        st.error(f"{request_id} failed: {result['request'].get('execution_error')}")


def reject(
    store: DynamoDBApprovalStore, request_id: str, approver: str, reason: str
) -> None:
    """Reject a request with a reason. Nothing is executed.

    Args:
        store: Finance request store.
        request_id: Request to reject.
        approver: Name recorded as the decision maker.
        reason: Why the request was rejected.
    """
    if not reason.strip():
        st.warning("Enter a reason before rejecting.")
        return
    if store.record_decision(request_id, "REJECTED", approver, reason.strip()) is None:
        st.warning(f"{request_id} was already decided.")
        return
    st.success(f"{request_id} rejected.")


def render_approver(approver: str) -> None:
    """Draw the pending requests with approve and reject actions.

    Args:
        approver: Name recorded on each decision.
    """
    _, store, _ = get_clients()
    st.button("Refresh")  # A click reruns the script, which reloads the list.

    if not approver.strip():
        st.warning("Enter an approver name in the sidebar.")
        return

    requests = store.list_pending_requests()
    if not requests:
        st.info("No pending requests.")
        return

    for request in requests:
        request_id = request["request_id"]
        with st.container(border=True):
            st.markdown(
                f"**{request_id}** · `{request['tool_name']}` · "
                f"**{request['amount']} {request['currency']}**"
            )
            st.caption(
                f"Customer {request['customer_id']} · "
                f"created {request['created_at']} UTC"
            )
            reason = st.text_input(
                "Reason (required to reject)", key=f"reason-{request_id}"
            )
            approve_col, reject_col = st.columns(2)
            if approve_col.button(
                "Approve", key=f"approve-{request_id}", type="primary"
            ):
                approve(store, request_id, approver.strip())
            if reject_col.button("Reject", key=f"reject-{request_id}"):
                reject(store, request_id, approver.strip(), reason)


def main() -> None:
    """Build the page: sidebar, chat tab and approver tab."""
    st.set_page_config(page_title="HITL Payments", page_icon="💳")
    init_state()
    st.title("HITL Payments Agent")
    approver = st.sidebar.text_input("Approver name", value="demo-approver")

    chat_tab, approver_tab = st.tabs(["Chat", "Approver"])
    with chat_tab:
        render_chat()
    with approver_tab:
        render_approver(approver)


if __name__ == "__main__":
    main()
