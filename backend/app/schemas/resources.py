"""Request/response schemas for core REST resources."""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from app.db.models import (
    GateStatus,
    JobStatus,
    MoleculeOrigin,
    RunStatus,
    StructureSource,
)
from app.schemas.common import ORMModel


# ------------------------------------------------------------- Project
class ProjectCreate(BaseModel):
    name: str
    description: str | None = None


class ProjectOut(ORMModel):
    id: str
    name: str
    description: str | None = None


# ------------------------------------------------------------- Target
class TargetCreate(BaseModel):
    """Create a target by any one identifier; connectors resolve the rest."""

    gene_symbol: str | None = None
    uniprot_id: str | None = None
    pdb_id: str | None = None


class TargetOut(ORMModel):
    id: str
    project_id: str
    gene_symbol: str | None = None
    uniprot_id: str | None = None
    organism: str | None = None
    annotations: dict[str, Any] = Field(default_factory=dict)
    provenance: dict[str, Any] = Field(default_factory=dict)


# ------------------------------------------------------------- Structure / Pocket
class StructureOut(ORMModel):
    id: str
    target_id: str
    source: StructureSource
    identifier: str
    title: str | None = None
    resolution: float | None = None
    method: str | None = None
    has_ligand: bool = False
    plddt_mean: float | None = None
    raw_artifact_key: str | None = None
    prepared_artifact_key: str | None = None


class PocketOut(ORMModel):
    id: str
    structure_id: str
    rank: int
    name: str | None = None
    score: float | None = None
    probability: float | None = None
    center_x: float | None = None
    center_y: float | None = None
    center_z: float | None = None
    size_x: float | None = None
    size_y: float | None = None
    size_z: float | None = None
    residues: list[Any] = Field(default_factory=list)


# ------------------------------------------------------------- Molecule
class MoleculeCreate(BaseModel):
    smiles: str
    name: str | None = None
    origin: MoleculeOrigin = MoleculeOrigin.uploaded


class MoleculeBatchCreate(BaseModel):
    smiles_list: list[str]
    origin: MoleculeOrigin = MoleculeOrigin.uploaded


class MoleculeOut(ORMModel):
    id: str
    project_id: str
    name: str | None = None
    smiles: str
    inchikey: str | None = None
    origin: MoleculeOrigin
    descriptors: dict[str, Any] = Field(default_factory=dict)
    svg_artifact_key: str | None = None


class MoleculeScoreOut(ORMModel):
    id: str
    molecule_id: str
    tool: str
    key: str
    value_num: float | None = None
    value_json: dict[str, Any] | None = None
    pose_artifact_key: str | None = None


# ------------------------------------------------------------- Job
class JobOut(ORMModel):
    id: str
    tool: str
    status: JobStatus
    gate_status: GateStatus | None = None
    queue: str
    progress: float = 0.0
    result: dict[str, Any] = Field(default_factory=dict)
    error: str | None = None
    node_id: str | None = None
    run_id: str | None = None


# ------------------------------------------------------------- Pipeline
class PipelineRunCreate(BaseModel):
    name: str
    dag: dict[str, Any] = Field(default_factory=dict)
    params: dict[str, Any] = Field(default_factory=dict)


class PipelineRunOut(ORMModel):
    id: str
    project_id: str
    name: str
    status: RunStatus
    dag: dict[str, Any] = Field(default_factory=dict)
    params: dict[str, Any] = Field(default_factory=dict)
    state: dict[str, Any] = Field(default_factory=dict)


class GateDecision(BaseModel):
    """Human-in-the-loop checkpoint decision."""

    node_id: str
    approved_molecule_ids: list[str] = Field(default_factory=list)
    rejected_molecule_ids: list[str] = Field(default_factory=list)
    note: str | None = None
