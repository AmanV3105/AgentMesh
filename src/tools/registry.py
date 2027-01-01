from __future__ import annotations

from langchain_core.tools import BaseTool

from src.models.state import AgentRole
from src.tools.files import file_read_tool, file_write_tool
from src.tools.web_search import web_search_tool

# Static per-agent tool permissions.
_AGENT_TOOL_SCOPE: dict[AgentRole, list[str]] = {
    AgentRole.SUPERVISOR: [],
    AgentRole.RESEARCHER: ["web_search_tool", "file_read_tool"],
    AgentRole.ANALYST: ["file_read_tool"],
    AgentRole.WRITER: ["file_read_tool", "file_write_tool"],
    AgentRole.REVIEWER: ["file_read_tool"],
}

_ALL_TOOLS: dict[str, BaseTool] = {
    "web_search_tool": web_search_tool,
    "file_read_tool": file_read_tool,
    "file_write_tool": file_write_tool,
}

# Tools that require human-in-the-loop approval before execution
APPROVAL_REQUIRED_TOOLS: set[str] = {"file_write_tool"}


class ToolRegistry:
    """Scoped tool registry — each agent only sees tools it's authorized to use."""

    def __init__(self) -> None:
        self._scopes = dict(_AGENT_TOOL_SCOPE)
        self._tools = dict(_ALL_TOOLS)

    def get_tools_for_agent(self, role: AgentRole) -> list[BaseTool]:
        allowed = self._scopes.get(role, [])
        return [self._tools[name] for name in allowed if name in self._tools]

    def requires_approval(self, tool_name: str) -> bool:
        return tool_name in APPROVAL_REQUIRED_TOOLS
