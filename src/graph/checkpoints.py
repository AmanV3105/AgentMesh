from __future__ import annotations

import logging

from langchain_core.messages import AIMessage

from src.models.state import AgentRole, PipelineState

logger = logging.getLogger(__name__)


async def approval_gate_node(state: PipelineState) -> dict:
    """Human-in-the-loop checkpoint.

    When the graph reaches this node, it pauses execution.
    The FastAPI layer surfaces the approval request, and when
    the human responds, the API starts the graph at this gate with saved state.
    """
    if state.approved is True:
        logger.info("Approval granted for task %s", state.task_id)

        from src.tools.web_search import file_write_tool

        errors = []
        for call in state.pending_tool_calls:
            if call["tool_name"] == "file_write_tool":
                try:
                    await file_write_tool.ainvoke(call["arguments"])
                except Exception as exc:
                    errors.append(f"Approved write failed: {exc}")
        messages = [AIMessage(content="Approval gate: APPROVED — resuming pipeline.")]

        return {
            "pending_approval": False,
            "pending_tool_calls": [],
            "status": "running",
            "approved": None,
            "approval_context": "",
            "next_agent": AgentRole.SUPERVISOR,
            "messages": messages,
            "errors": errors,
        }
    elif state.approved is False:
        logger.info("Approval denied for task %s", state.task_id)
        return {
            "pending_approval": False,
            "pending_tool_calls": [],
            "status": "running",
            "approved": None,
            "approval_context": "",
            "next_agent": AgentRole.SUPERVISOR,
            "errors": [f"Human rejected action: {state.approval_context}"],
            "messages": [AIMessage(content="Approval gate: DENIED — action skipped.")],
        }
    else:
        logger.info("Waiting for human approval on task %s: %s", state.task_id, state.approval_context)
        return {
            "pending_approval": True,
            "status": "awaiting_approval",
        }
