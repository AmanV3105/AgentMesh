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
