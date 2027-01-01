from __future__ import annotations

import json
import logging

from langchain_core.tools import tool

from src.config import settings

logger = logging.getLogger(__name__)


@tool
async def web_search_tool(query: str) -> str:
    """Search the web for real-time information about a topic, company, or market.

    Args:
        query: The search query string.

    Returns:
        JSON string with search results containing title, snippet, and url.
    """
    if not settings.tavily_api_key:
        raise RuntimeError("TAVILY_API_KEY is required for web search.")

    from tavily import TavilyClient

    logger.info("Performing live search using Tavily for query: %s", query)
    client = TavilyClient(api_key=settings.tavily_api_key)
    response = client.search(query=query, search_depth="advanced", max_results=5)
    results = [
        {
            "title": item.get("title", "No Title"),
            "url": item.get("url", ""),
            "snippet": item.get("content", ""),
            "relevance": item.get("score", 0.8),
        }
        for item in response.get("results", [])
    ]
    if not results:
        raise RuntimeError("Tavily returned no results; no live evidence available.")
    return json.dumps(results, indent=2)


@tool
async def file_read_tool(file_path: str) -> str:
    """Read content from a file via MCP file system access.

    Args:
        file_path: Path to the file to read.

    Returns:
        The file contents as a string.
    """
    return await _call_file_tool("read_file", {"path": file_path})


@tool
async def file_write_tool(file_path: str, content: str) -> str:
    """Write a workspace-relative file through the tool server after human approval."""
    return await _call_file_tool("write_file", {"path": file_path, "content": content})


async def _call_file_tool(name: str, arguments: dict) -> str:
    from src.tools.mcp_client import MCPToolClient

    client = MCPToolClient()
    try:
        result = await client.call_tool(name, arguments)
        if result.get("error") or result.get("isError"):
            raise RuntimeError(str(result))
        return "\n".join(item["text"] for item in result.get("content", []) if item.get("type") == "text")
    finally:
        await client.close()
