"""Regression checks for the demo's approval, evidence, and file boundaries."""
import json
from unittest.mock import AsyncMock, patch

import pytest

from src.config import settings
from src.tools.files import resolve_workspace_path
from src.agents.reviewer import reviewer_node
from src.api import routes
from src.graph.builder import build_graph
from src.models.state import AgentRole, CostEntry, PipelineState
from src.observability.cost_tracker import CostTracker
from src.tools.files import file_read_tool, file_write_tool


def test_workspace_boundary(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "workspace_root", str(tmp_path / "work"))
    assert resolve_workspace_path("report.md") == tmp_path / "work" / "report.md"
    with pytest.raises(ValueError):
        resolve_workspace_path("../work-secret/key")


@pytest.mark.asyncio
@pytest.mark.parametrize("approved", [True, False])
async def test_api_approval_resumes_exact_saved_write(async_client, approved):
    state = PipelineState(
        task_id="approval-test", pending_approval=True, status="awaiting_approval",
        draft_report="Saved report", review_passed=True,
        pending_tool_calls=[{"tool_name": "file_write_tool", "arguments": {
            "file_path": "report.md", "content": "Saved report"}}],
    )
    routes._active_runs[state.task_id] = {"state": state, "task": None}

    async def complete(state):
        return {"next_agent": "complete"}

    try:
        with patch("src.graph.builder.supervisor_node", complete), patch(
            "src.tools.files.file_write_tool"
        ) as write, patch("src.api.routes.get_compiled_graph", return_value=build_graph().compile()):
            write.ainvoke = AsyncMock()
            response = await async_client.post(
                f"/api/v1/run/{state.task_id}/approve", json={"approved": approved}
            )
            assert response.status_code == 200
            await routes._active_runs[state.task_id]["task"]
            if approved:
                write.ainvoke.assert_awaited_once_with({"file_path": "report.md", "content": "Saved report"})
            else:
                write.ainvoke.assert_not_awaited()
            final = routes._active_runs[state.task_id]["state"]
            assert not final.pending_approval
            assert final.pending_tool_calls == []
            assert final.completed
    finally:
        routes._active_runs.pop(state.task_id, None)


@pytest.mark.asyncio
@pytest.mark.parametrize("content", ["invalid JSON", json.dumps({"overall_pass": True, "review": []}), json.dumps({
    "overall_pass": True, "review": [{"section": "Summary", "rating": 1, "feedback": "Bad"}]
})])
async def test_bad_review_cannot_pass(content):
    with patch("src.agents.reviewer.run_agent_llm", new_callable=AsyncMock) as llm:
        llm.return_value = {"content": content, "cost_entry": CostEntry(agent=AgentRole.REVIEWER)}
        result = await reviewer_node(PipelineState(draft_report="Draft"))
    assert result["review_passed"] is False


@pytest.mark.asyncio
async def test_local_file_tools_respect_workspace(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "workspace_root", str(tmp_path))
    await file_write_tool.ainvoke({"file_path": "reports/report.md", "content": "Demo"})
    assert await file_read_tool.ainvoke({"file_path": "reports/report.md"}) == "Demo"
    with pytest.raises(ValueError):
        await file_read_tool.ainvoke({"file_path": "../secret.txt"})
    with pytest.raises(ValueError):
        await file_write_tool.ainvoke({"file_path": "../secret.txt", "content": "Blocked"})


def test_zero_model_price():
    assert CostTracker(input_cost_per_m=0, output_cost_per_m=0).compute_cost(1000, 1000) == 0


@pytest.mark.asyncio
async def test_writer_tool_request_pauses_before_execution(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "workspace_root", str(tmp_path))
    from unittest.mock import MagicMock

    from langchain_core.messages import AIMessage

    from tests.test_integration import _build_llm_side_effects

    replies = _build_llm_side_effects()
    replies[5] = AIMessage(content="", tool_calls=[{
        "name": "file_write_tool", "args": {"file_path": "report.md", "content": "Draft"},
        "id": "write-1", "type": "tool_call",
    }])
    llm = MagicMock()
    llm.ainvoke = AsyncMock(side_effect=replies)
    llm.bind_tools.return_value = llm
    with patch("src.agents.base.get_llm", return_value=llm):
        result = await build_graph().compile().ainvoke(PipelineState(query="Demo", max_iterations=10))
    assert result["pending_approval"]
    assert result["status"] == "awaiting_approval"
    assert result["draft_report"] == "Draft"
    assert result["pending_tool_calls"][0]["arguments"]["file_path"] == "report.md"
    assert not (tmp_path / "report.md").exists()
    assert llm.ainvoke.await_count == 6


@pytest.mark.asyncio
async def test_search_outage_does_not_fabricate_results(monkeypatch):
    from src.config import settings
    from src.tools.web_search import web_search_tool

    monkeypatch.setattr(settings, "tavily_api_key", "test-key")
    with patch("tavily.TavilyClient") as client:
        client.return_value.search.side_effect = RuntimeError("Search offline")
        with pytest.raises(RuntimeError, match="Search offline"):
            await web_search_tool.ainvoke({"query": "Acme"})


@pytest.mark.asyncio
async def test_search_requires_tavily_key(monkeypatch):
    from src.config import settings
    from src.tools.web_search import web_search_tool

    monkeypatch.setattr(settings, "tavily_api_key", "")
    with patch("tavily.TavilyClient") as client:
        with pytest.raises(RuntimeError, match="TAVILY_API_KEY is required"):
            await web_search_tool.ainvoke({"query": "Acme"})
        client.assert_not_called()


@pytest.mark.asyncio
async def test_tavily_search_normalizes_results(monkeypatch):
    from src.config import settings
    from src.tools.web_search import web_search_tool

    monkeypatch.setattr(settings, "tavily_api_key", "test-key")
    with patch("tavily.TavilyClient") as client:
        client.return_value.search.return_value = {"results": [{
            "title": "Acme", "url": "https://example.com", "content": "Evidence", "score": 0.9,
        }]}
        result = json.loads(await web_search_tool.ainvoke({"query": "Acme"}))
        client.assert_called_once_with(api_key="test-key")
        client.return_value.search.assert_called_once_with(
            query="Acme", search_depth="advanced", max_results=5
        )
    assert result == [{
        "title": "Acme", "url": "https://example.com", "snippet": "Evidence", "relevance": 0.9,
    }]


@pytest.mark.asyncio
async def test_empty_tavily_search_reports_no_evidence(monkeypatch):
    from src.config import settings
    from src.tools.web_search import web_search_tool

    monkeypatch.setattr(settings, "tavily_api_key", "test-key")
    with patch("tavily.TavilyClient") as client:
        client.return_value.search.return_value = {"results": []}
        with pytest.raises(RuntimeError, match="no live evidence"):
            await web_search_tool.ainvoke({"query": "Acme"})


def test_local_workspace_rejects_symlink_escape(tmp_path, monkeypatch):
    workspace = tmp_path / "workspace"
    outside = tmp_path / "outside"
    workspace.mkdir()
    outside.mkdir()
    (workspace / "linked").symlink_to(outside, target_is_directory=True)
    monkeypatch.setattr(settings, "workspace_root", str(workspace))
    with pytest.raises(ValueError):
        resolve_workspace_path("linked/secret.txt")
