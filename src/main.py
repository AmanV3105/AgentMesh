from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from src.api.routes import router
from src.observability.langsmith_client import get_langsmith

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    logger.info("Starting AgentMesh service")
    client = get_langsmith()
    yield
    logger.info("Shutting down AgentMesh service")
    if client is not None:
        await asyncio.to_thread(client.flush)


app = FastAPI(
    title="AgentMesh API",
    description="AgentMesh — Multi-agent research task orchestration with LangGraph, MCP, and LangSmith",
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(router)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("src.main:app", host="0.0.0.0", port=8000, reload=True)
