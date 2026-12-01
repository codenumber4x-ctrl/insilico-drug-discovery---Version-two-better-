"""BaseToolAdapter — the universal plugin contract for every scientific tool.

Lifecycle (enforced by :meth:`run`)::

    validate_input  ->  run_in_isolated_env  ->  parse_artifacts  ->  ToolResult

Every adapter (docking, cheminformatics, ADMET, retrosynthesis, and the Phase-2
GPU plugins) subclasses this. Adapters communicate only via JSON-serializable
Pydantic inputs/outputs and files in the ArtifactStore — never shared Python
state — so each can run in its own micromamba env / Celery queue.

This module imports NOTHING scientific, so it is importable from any env and
from plain Python (used by the API to describe adapters and by workers to run
them).
"""
from __future__ import annotations

import subprocess
import time
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Generic, TypeVar

from pydantic import BaseModel

TInput = TypeVar("TInput", bound=BaseModel)


class ToolExecutionError(RuntimeError):
    """Raised when an adapter's isolated-env step fails."""


class BaseToolAdapter(ABC, Generic[TInput]):
    #: Registry name (must match app.services.tool_registry).
    name: str = "base"
    #: micromamba env / celery queue this adapter runs in.
    env: str = "chem"
    #: Pydantic model class for validated input.
    input_model: type[BaseModel]

    # ---- lifecycle ---------------------------------------------------
    def validate_input(self, raw: dict[str, Any]) -> TInput:
        return self.input_model.model_validate(raw)  # type: ignore[return-value]

    @abstractmethod
    def run_in_isolated_env(self, data: TInput, workdir: Path) -> dict[str, Any]:
        """Do the real work inside this adapter's env. Return raw results."""

    @abstractmethod
    def parse_artifacts(self, raw: dict[str, Any], data: TInput, workdir: Path) -> dict[str, Any]:
        """Turn raw outputs + on-disk files into a serializable result dict.

        Return ``{"data": {...}, "artifacts": {name: store_key}, "warnings": [...]}``.
        """

    def run(self, raw: dict[str, Any], workdir: str | Path) -> dict[str, Any]:
        """Full validated lifecycle. Returns a ToolResult-shaped dict."""
        from app.schemas.common import ToolResult, ToolStatus  # lazy; API env

        workdir = Path(workdir)
        workdir.mkdir(parents=True, exist_ok=True)
        started = time.time()
        try:
            data = self.validate_input(raw)
            raw_out = self.run_in_isolated_env(data, workdir)
            parsed = self.parse_artifacts(raw_out, data, workdir)
            result = ToolResult(
                tool=self.name,
                status=ToolStatus.ok,
                data=parsed.get("data", {}),
                artifacts=parsed.get("artifacts", {}),
                warnings=parsed.get("warnings", []),
                runtime_seconds=round(time.time() - started, 3),
                env=self.env,
            )
        except Exception as exc:  # noqa: BLE001
            result = ToolResult(
                tool=self.name,
                status=ToolStatus.failed,
                error=f"{type(exc).__name__}: {exc}",
                runtime_seconds=round(time.time() - started, 3),
                env=self.env,
            )
        return result.model_dump(mode="json")


def run_subprocess(
    cmd: list[str],
    cwd: str | Path | None = None,
    env: dict[str, str] | None = None,
    timeout: int | None = None,
    check: bool = True,
) -> subprocess.CompletedProcess:
    """Run an external CLI (Vina, P2Rank, ...) capturing stdout/stderr.

    Adapters that shell out to binaries use this; it raises
    :class:`ToolExecutionError` with captured output on non-zero exit.
    """
    proc = subprocess.run(
        [str(c) for c in cmd],
        cwd=str(cwd) if cwd else None,
        env=env,
        timeout=timeout,
        capture_output=True,
        text=True,
    )
    if check and proc.returncode != 0:
        raise ToolExecutionError(
            f"Command failed ({proc.returncode}): {' '.join(map(str, cmd))}\n"
            f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        )
    return proc
