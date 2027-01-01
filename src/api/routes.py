from __future__ import annotations

import asyncio
import logging
import uuid
from typing import Any

from fastapi import APIRouter, HTTPException
from langchain_core.messages import HumanMessage

from src.graph.builder import get_compiled_graph
from src.models.api import (
    ApprovalRequest,
    ApprovalResponse,
    RunRequest,
    RunResponse,
    RunStatus,
)
from src.models.state import PipelineState
from src.observability.cost_tracker import CostTracker
from src.observability.langsmith_client import trace_pipeline

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1", tags=["agentmesh"])

# Run state and background task handles live only in this process.
_active_runs: dict[str, dict[str, Any]] = {}


def _load_run(task_id: str) -> PipelineState:
    if task_id not in _active_runs:
        raise HTTPException(status_code=404, detail=f"Task {task_id} not found")
    return _active_runs[task_id]["state"]


async def _execute(state: PipelineState) -> None:
    try:
        with trace_pipeline(state.task_id):
            result = await get_compiled_graph().ainvoke(state, {"recursion_limit": 100})
        state = PipelineState(**result) if isinstance(result, dict) else result
    except Exception as exc:
        logger.exception("Pipeline %s failed", state.task_id)
        state.status = "failed"
        state.errors.append(str(exc))
        # A failed resume must not remain displayed as waiting for approval.
        state.pending_approval = False
    _active_runs[state.task_id]["state"] = state


@router.post("/run", response_model=RunResponse)
async def start_run(request: RunRequest) -> RunResponse:
    state = PipelineState(
        task_id=str(uuid.uuid4()),
        query=request.query,
        company_or_topic=request.company_or_topic or request.query,
        max_iterations=request.max_iterations,
        status="running",
    )
    _active_runs[state.task_id] = {"state": state, "task": None}
    _active_runs[state.task_id]["task"] = asyncio.create_task(_execute(state))
    return RunResponse(task_id=state.task_id, status="started")


@router.get("/run/{task_id}", response_model=RunStatus)
async def get_run_status(task_id: str) -> RunStatus:
    state = _load_run(task_id)
    return RunStatus(
        task_id=task_id,
        status=state.status,
        current_agent=state.next_agent,
        iteration=state.iteration,
        pending_approval=state.pending_approval,
        approval_context=state.approval_context,
        pending_tool_calls=state.pending_tool_calls,
        cost_so_far=CostTracker.aggregate(state.cost_ledger),
        errors=state.errors,
    )


@router.get("/run/{task_id}/result", response_model=RunResponse)
async def get_run_result(task_id: str) -> RunResponse:
    state = _load_run(task_id)
    return RunResponse(
        task_id=task_id,
        status=state.status,
        final_report=state.final_report,
        cost_ledger=state.cost_ledger,
        total_cost_usd=state.total_cost_usd,
        review_feedback=state.review_feedback,
        iterations=state.iteration,
        errors=state.errors,
    )


@router.post("/run/{task_id}/approve", response_model=ApprovalResponse)
async def approve_action(task_id: str, request: ApprovalRequest) -> ApprovalResponse:
    state = _load_run(task_id)
    task = _active_runs[task_id]["task"]
    if task is not None and not task.done():
        raise HTTPException(status_code=409, detail="Task is already executing")
    if not state.pending_approval:
        raise HTTPException(status_code=400, detail="No pending approval for this task")

    state.approved = request.approved
    state.status = "running"
    if request.reason:
        state.messages.append(HumanMessage(content=f"Human checkpoint feedback: {request.reason}"))
    _active_runs[task_id]["task"] = asyncio.create_task(_execute(state))
    action = "approved" if request.approved else "denied"
    return ApprovalResponse(
        task_id=task_id,
        status=f"action_{action}",
        message=f"Action {action}. Pipeline will resume.",
    )


@router.get("/health")
async def health_check() -> dict[str, str]:
    return {"status": "healthy", "service": "agentmesh"}
