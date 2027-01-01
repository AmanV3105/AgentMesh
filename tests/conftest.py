from __future__ import annotations

import pytest
from httpx import ASGITransport, AsyncClient

from src.config import settings
from src.observability.langsmith_client import get_langsmith
from src.main import app
from src.api.routes import _active_runs


@pytest.fixture(autouse=True)
def _disable_external_tracing(monkeypatch):
    monkeypatch.setattr(settings, "langsmith_tracing", False)
    monkeypatch.setattr(settings, "langsmith_api_key", "")
    monkeypatch.setenv("LANGSMITH_TRACING", "false")
    get_langsmith.cache_clear()
    yield
    get_langsmith.cache_clear()


@pytest.fixture
async def async_client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


@pytest.fixture(autouse=True)
async def isolated_runs():
    yield
    tasks = [run["task"] for run in _active_runs.values() if run["task"] is not None]
    for task in tasks:
        if not task.done():
            task.cancel()
    if tasks:
        import asyncio
        await asyncio.gather(*tasks, return_exceptions=True)
    _active_runs.clear()
