"""Shared Pydantic v2 contracts used across tools, jobs, and pipelines."""
from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ORMModel(BaseModel):
    """Base for response models read from ORM objects."""

    model_config = ConfigDict(from_attributes=True)


class License(str, Enum):
    """Permissive / commercial-viable licenses allowed in core."""

    MIT = "MIT"
    BSD3 = "BSD-3-Clause"
    APACHE2 = "Apache-2.0"
    LGPL2 = "LGPL-2.1"
    LGPL3 = "LGPL-3.0-or-later"
    CC_BY_4 = "CC-BY-4.0"
    CC_BY_SA_3 = "CC-BY-SA-3.0"


class Provenance(BaseModel):
    """License-safety audit record attached to every ingested datum."""

    source: str                                   # e.g. "chembl", "rcsb"
    source_id: str | None = None
    url: str | None = None
    license: str | None = None                    # record-data license (data != code)
    retrieved_at: datetime | None = None
    extra: dict[str, Any] = Field(default_factory=dict)


class ToolStatus(str, Enum):
    ok = "ok"
    failed = "failed"
    skipped = "skipped"


class ToolResult(BaseModel):
    """Uniform return contract for every BaseToolAdapter.

    Workers serialize this to JSON; the DB reporter persists `data`/`artifacts`
    onto Job.result and MoleculeScore rows.
    """

    tool: str
    status: ToolStatus = ToolStatus.ok
    data: dict[str, Any] = Field(default_factory=dict)
    # Map of logical name -> artifact-store key (e.g. {"pose_sdf": "projects/.../x.sdf"}).
    artifacts: dict[str, str] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)
    error: str | None = None
    # License/provenance for tool + any produced/consumed external data.
    provenance: list[Provenance] = Field(default_factory=list)
    runtime_seconds: float | None = None
    env: str | None = None                        # micromamba env it ran in


class BoundingBox(BaseModel):
    """Docking search box (Å), e.g. derived from a P2Rank pocket."""

    center_x: float
    center_y: float
    center_z: float
    size_x: float = 22.5
    size_y: float = 22.5
    size_z: float = 22.5
