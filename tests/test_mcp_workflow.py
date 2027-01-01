"""Whole-workflow tests through the standard MCP protocol, with mocked LLMs."""
from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import ASGITransport, AsyncClient
from langchain_core.messages import AIMessage
from fastmcp import Client, FastMCP

from mcp_server.server import mcp
from src.api import routes
from src.config import settings
from tests.test_integration import _build_llm_side_effects, _make_mock_response


def model_with(replies):
    model = MagicMock()
    model.ainvoke = AsyncMock(side_effect=replies)
    model.bind_tools.return_value = model
    return model


async def tool(client, name, arguments):
    result = await client.call_tool(name, arguments)
    assert not result.is_error, result.content
    return result.structured_content


@pytest.mark.asyncio
async def test_full_pipeline_can_run_entirely_through_mcp():
    llm = model_with(_build_llm_side_effects())
    server = mcp
    assert isinstance(server, FastMCP)
    async with Client(server) as client:
        tools = await client.list_tools()
        assert {t.name for t in tools} == {
            "start_research", "get_research_status", "get_research_result", "respond_to_approval",
        }
        by_name = {t.name: t for t in tools}
        assert by_name["get_research_status"].annotations.read_only_hint is True
        assert by_name["respond_to_approval"].annotations.destructive_hint is True
        with patch("src.agents.base.get_llm", return_value=llm):
            started = await tool(client, "start_research", {"topic": "Analyze Acme"})
            status = await tool(client, "get_research_status", {"task_id": started["task_id"]})
        assert status["status"] == "completed"
        result = await tool(client, "get_research_result", {"task_id": started["task_id"]})
        assert result["final_report"].startswith("# Report")
        assert result["review_feedback"]
        assert result["total_cost_usd"] > 0
        assert llm.ainvoke.await_count == 9


@pytest.mark.asyncio
@pytest.mark.parametrize("approved", [True, False])
async def test_mcp_approval_controls_real_workspace_write(tmp_path, monkeypatch, approved):
    monkeypatch.setattr(settings, "workspace_root", str(tmp_path))
    replies = _build_llm_side_effects()
    replies[5] = AIMessage(content="", tool_calls=[{
        "name": "file_write_tool", "args": {"file_path": "report.md", "content": "Saved draft"},
        "id": "write-1", "type": "tool_call",
    }])
    llm = model_with(replies)
    with patch("src.agents.base.get_llm", return_value=llm):
        async with Client(mcp) as client:
            started = await tool(client, "start_research", {"topic": "Acme"})
            task_id = started["task_id"]
            status = await tool(client, "get_research_status", {"task_id": task_id})
            assert status["status"] == "awaiting_approval"
            assert status["pending_tool_calls"][0]["arguments"] == {
                "file_path": "report.md", "content": "Saved draft",
            }
            assert not (tmp_path / "report.md").exists()
            await tool(client, "respond_to_approval", {"task_id": task_id, "approved": approved})
            final = await tool(client, "get_research_status", {"task_id": task_id})
            assert final["status"] == "completed"
            assert not final["pending_approval"]
            result = await tool(client, "get_research_result", {"task_id": task_id})
            assert result["final_report"] == "Saved draft"
            if approved:
                assert (tmp_path / "report.md").read_text() == "Saved draft"
            else:
                assert not (tmp_path / "report.md").exists()


@pytest.mark.asyncio
async def test_mcp_reviewer_revision_loop():
    replies = _build_llm_side_effects()
    replies[7] = _make_mock_response(
        '{"review":[{"section":"Summary","rating":2,"feedback":"Add detail",'
        '"requires_revision":true}],"overall_pass":false}'
    )
    replies[8:] = [
        _make_mock_response('{"next_agent":"writer"}'),
        _make_mock_response("# Revised report"),
        _make_mock_response('{"next_agent":"reviewer"}'),
        _build_llm_side_effects()[7],
        _make_mock_response('{"next_agent":"complete"}'),
    ]
    llm = model_with(replies)
    with patch("src.agents.base.get_llm", return_value=llm):
        async with Client(mcp) as client:
            start = await tool(client, "start_research", {"topic": "Acme"})
            await tool(client, "get_research_status", {"task_id": start["task_id"]})
            result = await tool(client, "get_research_result", {"task_id": start["task_id"]})
    assert result["final_report"] == "# Revised report"
    assert llm.ainvoke.await_count == 13


@pytest.mark.asyncio
async def test_mcp_errors_are_model_readable():
    async with Client(mcp) as client:
        for name in ("get_research_status", "get_research_result", "respond_to_approval"):
            args = {"task_id": "missing"}
            if name == "respond_to_approval":
                args["approved"] = True
            result = await client.call_tool(name, args, raise_on_error=False)
            assert result.is_error
            assert "not found" in result.content[0].text
        for args in ({"topic": "  "}, {"topic": "Acme", "max_iterations": 21}):
            result = await client.call_tool("start_research", args, raise_on_error=False)
            assert result.is_error
        assert routes._active_runs == {}


@pytest.mark.asyncio
async def test_wait_does_not_cancel_running_pipeline():
    started = asyncio.Event()
    release = asyncio.Event()

    async def slow_graph(state, config):
        started.set()
        await release.wait()
        return state.model_copy(update={"completed": True, "status": "completed"}).model_dump()

    graph = MagicMock()
    graph.ainvoke = slow_graph
    with patch("src.api.routes.get_compiled_graph", return_value=graph):
        async with Client(mcp) as client:
            run = await tool(client, "start_research", {"topic": "Acme"})
            await started.wait()
            status = await tool(client, "get_research_status", {
                "task_id": run["task_id"], "wait_seconds": 0,
            })
            assert status["status"] == "running"
            assert not routes._active_runs[run["task_id"]]["task"].cancelled()
            release.set()
            status = await tool(client, "get_research_status", {"task_id": run["task_id"]})
            assert status["status"] == "completed"


@pytest.mark.asyncio
async def test_streamable_http_initialization_discovery_and_workflow():
    headers = {"Accept": "application/json, text/event-stream"}
    llm = model_with(_build_llm_side_effects())
    http_app = mcp.http_app(json_response=True, stateless_http=True)
    async with http_app.router.lifespan_context(http_app):
        async with AsyncClient(
            transport=ASGITransport(app=http_app), base_url="http://localhost:8001", headers=headers,
        ) as client:
            async def rpc(method, params):
                response = await client.post("/mcp", json={
                    "jsonrpc": "2.0", "id": 1, "method": method, "params": params,
                })
                assert response.status_code == 200
                body = response.json()
                assert "error" not in body, body
                return body["result"]

            init = await rpc("initialize", {
                "protocolVersion": "2025-03-26", "capabilities": {},
                "clientInfo": {"name": "test-client", "version": "1.0"},
            })
            assert init["serverInfo"]["name"] == "AgentMesh"
            assert len((await rpc("tools/list", {}))["tools"]) == 4
            with patch("src.agents.base.get_llm", return_value=llm):
                start = await rpc("tools/call", {
                    "name": "start_research", "arguments": {"topic": "Acme"},
                })
                task_id = start["structuredContent"]["task_id"]
                status = await rpc("tools/call", {
                    "name": "get_research_status", "arguments": {"task_id": task_id},
                })
            assert status["structuredContent"]["status"] == "completed"
            result = await rpc("tools/call", {
                "name": "get_research_result", "arguments": {"task_id": task_id},
            })
            assert result["structuredContent"]["final_report"]
            assert (await client.get("/health")).status_code == 404
            assert (await client.post("/mcp/v1/tools/call", json={"method": "tools/call"})).status_code == 404


@pytest.mark.asyncio
async def test_mcp_researcher_uses_tavily(monkeypatch):
    from src.config import settings

    monkeypatch.setattr(settings, "tavily_api_key", "test-tavily-key")
    replies = _build_llm_side_effects()
    replies.insert(1, AIMessage(content="", tool_calls=[{
        "name": "web_search_tool", "args": {"query": "Acme competitors"},
        "id": "search-1", "type": "tool_call",
    }]))
    llm = model_with(replies)
    with patch("src.agents.base.get_llm", return_value=llm), patch("tavily.TavilyClient") as tavily:
        tavily.return_value.search.return_value = {"results": [{
            "title": "Evidence", "url": "https://example.com", "content": "Source details", "score": 0.9,
        }]}
        async with Client(mcp) as client:
            run = await tool(client, "start_research", {"topic": "Acme"})
            status = await tool(client, "get_research_status", {"task_id": run["task_id"]})
            assert status["status"] == "completed"
        tavily.return_value.search.assert_called_once_with(
            query="Acme competitors", search_depth="advanced", max_results=5,
        )


@pytest.mark.asyncio
async def test_mcp_surfaces_pipeline_failure():
    graph = MagicMock()
    graph.ainvoke = AsyncMock(side_effect=RuntimeError("Provider unavailable"))
    with patch("src.api.routes.get_compiled_graph", return_value=graph):
        async with Client(mcp) as client:
            run = await tool(client, "start_research", {"topic": "Acme"})
            status = await tool(client, "get_research_status", {"task_id": run["task_id"]})
            assert status["status"] == "failed"
            result = await tool(client, "get_research_result", {"task_id": run["task_id"]})
            assert "Provider unavailable" in result["errors"]
            assert not result["final_report"]
