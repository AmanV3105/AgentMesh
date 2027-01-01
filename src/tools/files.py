"""Local workspace file tools used by the agents."""
from pathlib import Path

from langchain_core.tools import tool

from src.config import settings


def resolve_workspace_path(file_path: str) -> Path:
    base = Path(settings.workspace_root).resolve()
    target = (base / file_path).resolve()
    if not target.is_relative_to(base):
        raise ValueError(f"Path is outside the workspace: {file_path}")
    return target


@tool
async def file_read_tool(file_path: str) -> str:
    """Read a UTF-8 file inside the configured workspace."""
    return resolve_workspace_path(file_path).read_text(encoding="utf-8")


@tool
async def file_write_tool(file_path: str, content: str) -> str:
    """Write a workspace file. The workflow requires human approval before calling this."""
    path = resolve_workspace_path(file_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return f"Written file: {file_path}"
