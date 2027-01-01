"""LangSmith configuration and native trace generation without a remote service."""
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from langchain_core.tracers.langchain import wait_for_all_tracers
from langsmith import Client
from langsmith.run_helpers import get_tracing_context

from src.config import settings
from src.graph.builder import build_graph
from src.models.state import PipelineState
from src.observability.langsmith_client import get_langsmith, trace_pipeline
from tests.test_integration import _build_llm_side_effects


@pytest.mark.parametrize("enabled,key", [(False, "test-key"), (True, "")])
def test_disabled_or_missing_key_does_not_create_client(monkeypatch, enabled, key):
    monkeypatch.setattr(settings, "langsmith_tracing", enabled)
    monkeypatch.setattr(settings, "langsmith_api_key", key)
    with patch("src.observability.langsmith_client.Client") as client:
        assert get_langsmith() is None
        with trace_pipeline("offline"):
            assert get_tracing_context()["enabled"] is False
        client.assert_not_called()


def test_client_configuration_and_reuse(monkeypatch):
    monkeypatch.setattr(settings, "langsmith_tracing", True)
    monkeypatch.setattr(settings, "langsmith_api_key", "test-key")
    monkeypatch.setattr(settings, "langsmith_endpoint", "https://api.smith.langchain.com")
    with patch("src.observability.langsmith_client.Client") as constructor:
        assert get_langsmith() is constructor.return_value
        assert get_langsmith() is constructor.return_value
        constructor.assert_called_once_with(
            api_key="test-key", api_url="https://api.smith.langchain.com"
        )


def test_initialization_failure_disables_tracing(monkeypatch):
    monkeypatch.setattr(settings, "langsmith_tracing", True)
    monkeypatch.setattr(settings, "langsmith_api_key", "test-key")
    with patch("src.observability.langsmith_client.Client", side_effect=RuntimeError("Unavailable")):
        with trace_pipeline("offline"):
            assert get_tracing_context()["enabled"] is False


def test_context_sets_metadata_and_restores_on_error(monkeypatch):
    monkeypatch.setattr(settings, "langsmith_project", "test-project")
    original = get_tracing_context()
    with patch("src.observability.langsmith_client.get_langsmith", return_value=MagicMock()):
        with pytest.raises(ValueError):
            with trace_pipeline("task-123"):
                context = get_tracing_context()
                assert context["enabled"] is True
                assert context["project_name"] == "test-project"
                assert context["metadata"]["task_id"] == "task-123"
                raise ValueError("Pipeline failed")
    assert get_tracing_context() == original


@pytest.mark.asyncio
async def test_native_graph_traces_use_configured_client():
    client = Client(api_key="test-key", auto_batch_tracing=False)
    llm = MagicMock()
    llm.ainvoke = AsyncMock(side_effect=_build_llm_side_effects())
    llm.bind_tools.return_value = llm
    with patch("src.observability.langsmith_client.get_langsmith", return_value=client), patch(
        "src.agents.base.get_llm", return_value=llm
    ), patch.object(Client, "create_run") as create, patch.object(Client, "update_run"):
        with trace_pipeline("traced-task"):
            result = await build_graph().compile().ainvoke(
                PipelineState(task_id="traced-task", query="Demo", max_iterations=10)
            )
        await asyncio.to_thread(wait_for_all_tracers)
        assert result["completed"]
        records = [call.kwargs for call in create.call_args_list]
        assert any(record.get("name") == "LangGraph" for record in records)
        assert any(record.get("name") == "researcher" for record in records)
        root = next(record for record in records if record.get("name") == "LangGraph")
        assert root["extra"]["metadata"]["task_id"] == "traced-task"
