"""FastMCP tools for the complete AgentMesh research lifecycle."""
from __future__ import annotations

import asyncio
from collections.abc import Awaitable
from contextlib import asynccontextmanager
from typing import Annotated, Any

from fastapi import HTTPException
from fastmcp import FastMCP
from fastmcp.exceptions import ToolError
from pydantic import BaseModel, Field

from src.api import routes
from src.models.api import ApprovalRequest, RunRequest
from src.observability.langsmith_client import get_langsmith


async def _api_result(call: Awaitable[BaseModel]) -> dict[str, Any]:
    """Reuse the same lifecycle as REST and expose failures as MCP tool errors."""
    try:
        result = await call
    except HTTPException as exc:
        raise ToolError(str(exc.detail)) from exc
    return result.model_dump(mode="json")


@asynccontextmanager
async def lifespan(server: FastMCP):
    client = get_langsmith()
    try:
        yield
    finally:
        if client is not None:
            await asyncio.to_thread(client.flush)


mcp = FastMCP(
    "AgentMesh",
    lifespan=lifespan,
    instructions=(
        "Use start_research for a user's company/topic research request. It runs the "
        "complete Groq supervisor, researcher, analyst, writer, and reviewer workflow. "
        "Keep its task_id. Use get_research_status to wait briefly and check progress. "
        "If still running, check again; do not start a duplicate job. If awaiting_approval, "
        "show the pending file path/content and ask the user to approve or deny, then use "
        "respond_to_approval only for that explicit choice. When completed or failed, use "
        "get_research_result and show the report, feedback, and any errors. Do not invent "
        "a report while a run is pending. Runs live in memory and disappear on restart."
    ),
)

@mcp.tool(annotations=dict(
    readOnlyHint=False, destructiveHint=False, idempotentHint=False, openWorldHint=True,
))
async def start_research(
    topic: Annotated[str, Field(min_length=1, description="Company, topic, or research question")],
    max_iterations: Annotated[int, Field(ge=1, le=20)] = 10,
) -> dict[str, Any]:
    """Start the full multi-agent research workflow for a topic; return its task_id.

    This starts background work using Groq and Tavily. Poll get_research_status with
    the returned ID, then call get_research_result. Do not start duplicate tasks.
    """
    if not topic.strip():
        raise ToolError("Topic must not be blank")
    result = await _api_result(routes.start_run(RunRequest(
        query=topic.strip(), company_or_topic=topic.strip(), max_iterations=max_iterations,
    )))
    return {"task_id": result["task_id"], "status": result["status"]}

@mcp.tool(annotations=dict(
    readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False,
))
async def get_research_status(
    task_id: str,
    wait_seconds: Annotated[int, Field(ge=0, le=20)] = 10,
) -> dict[str, Any]:
    """Check a research run, optionally waiting up to 20 seconds without cancelling it.

    If running, check again later. If awaiting_approval, show pending_tool_calls and
    ask the user before respond_to_approval. If completed/failed, get_research_result.
    """
    await _api_result(routes.get_run_status(task_id))
    task = routes._active_runs[task_id]["task"]
    if task is not None and not task.done() and wait_seconds:
        await asyncio.wait({task}, timeout=wait_seconds)
    return await _api_result(routes.get_run_status(task_id))

@mcp.tool(annotations=dict(
    readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False,
))
async def get_research_result(task_id: str) -> dict[str, Any]:
    """Retrieve a run's report, reviewer feedback, errors, iterations, and estimated cost.

    A running task may not have a report yet. Completion can be forced by the iteration
    limit; surface review feedback/errors rather than claiming guaranteed accuracy.
    """
    return await _api_result(routes.get_run_result(task_id))

@mcp.tool(annotations=dict(
    readOnlyHint=False, destructiveHint=True, idempotentHint=False, openWorldHint=False,
))
async def respond_to_approval(task_id: str, approved: bool, reason: str = "") -> dict[str, Any]:
    """Resume a waiting run with the user's explicit approval or denial of a file write.

    First show the pending file path/content from get_research_status and obtain the
    user's choice. approved=true permits the saved write; false skips it. Then poll
    get_research_status again. Never approve automatically on the user's behalf.
    """
    return await _api_result(routes.approve_action(
        task_id, ApprovalRequest(approved=approved, reason=reason),
    ))

if __name__ == "__main__":
    mcp.run(
        transport="http",
        host="0.0.0.0",
        port=8001,
    )
