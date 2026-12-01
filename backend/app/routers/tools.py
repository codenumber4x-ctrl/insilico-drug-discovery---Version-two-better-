"""/tools — introspection of available tool adapters (phase, env, license)."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.services.tool_registry import TOOLS, ToolSpec, get_tool

router = APIRouter(prefix="/tools", tags=["tools"])


@router.get("", response_model=list[ToolSpec])
def list_tools() -> list[ToolSpec]:
    return TOOLS


@router.get("/{name}", response_model=ToolSpec)
def get_tool_spec(name: str) -> ToolSpec:
    spec = get_tool(name)
    if spec is None:
        raise HTTPException(status_code=404, detail="Unknown tool")
    return spec
