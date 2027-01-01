from __future__ import annotations

import logging
from collections.abc import Iterator
from contextlib import contextmanager
from functools import lru_cache

from langsmith import Client, tracing_context

from src.config import settings

logger = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def get_langsmith() -> Client | None:
    """Create one tracing client only when tracing and credentials are configured."""
    if not settings.langsmith_tracing or not settings.langsmith_api_key:
        return None
    try:
        return Client(
            api_key=settings.langsmith_api_key,
            api_url=settings.langsmith_endpoint,
        )
    except Exception as exc:
        logger.warning("Unable to initialize LangSmith tracing: %s", exc)
        return None


@contextmanager
def trace_pipeline(task_id: str) -> Iterator[None]:
    """Scope native LangGraph, model, and tool tracing to one pipeline execution."""
    client = get_langsmith()
    with tracing_context(
        enabled=client is not None,
        client=client,
        project_name=settings.langsmith_project,
        metadata={"task_id": task_id},
    ):
        yield
