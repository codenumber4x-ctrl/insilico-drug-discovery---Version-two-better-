"""SQLAlchemy 2.0 ORM models for OpenForge-CADD.

Entity map:
    Project 1─* Target 1─* Structure 1─* Pocket
    Target  1─* AssayRecord *─1 Molecule
    Project 1─* Molecule 1─* MoleculeScore
    Project 1─* PipelineRun 1─* Job
    Job     *─1 Molecule (optional, for per-ligand tool jobs)

Design notes:
* All free-form / tool-specific payloads live in JSON columns so tool adapters
  can evolve their output schemas without migrations.
* ``provenance`` captures {source, license, retrieved_at, url} for license-safety
  auditing of every externally ingested record.
"""
from __future__ import annotations

import enum
import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.ext.mutable import MutableDict, MutableList
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

# JSON columns wrapped so in-place mutations (d["k"] = v, lst.append(...)) are
# tracked by the ORM and actually persisted — avoids a silent-data-loss footgun.
JSONDict = MutableDict.as_mutable(JSON)
JSONList = MutableList.as_mutable(JSON)


def _uuid() -> str:
    return str(uuid.uuid4())


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    """Declarative base with portable JSON (works on Postgres + SQLite tests)."""


# ----------------------------------------------------------------- enums
class JobStatus(str, enum.Enum):
    pending = "pending"
    queued = "queued"
    running = "running"
    succeeded = "succeeded"
    failed = "failed"
    cancelled = "cancelled"


class RunStatus(str, enum.Enum):
    draft = "draft"
    running = "running"
    paused = "paused"            # halted at a Human Checkpoint
    awaiting_review = "awaiting_review"
    completed = "completed"
    failed = "failed"
    cancelled = "cancelled"


class GateStatus(str, enum.Enum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"


class StructureSource(str, enum.Enum):
    rcsb = "rcsb"
    alphafold = "alphafold"
    uploaded = "uploaded"


class MoleculeOrigin(str, enum.Enum):
    chembl = "chembl"
    bindingdb = "bindingdb"
    pubchem = "pubchem"
    uploaded = "uploaded"
    sketched = "sketched"       # drawn in Ketcher
    generated = "generated"     # from a generative tool (Phase 2)


# ----------------------------------------------------------------- mixins
class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_now, onupdate=_now
    )


# ----------------------------------------------------------------- models
class Project(Base, TimestampMixin):
    __tablename__ = "projects"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)

    targets: Mapped[list["Target"]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
    molecules: Mapped[list["Molecule"]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
    pipeline_runs: Mapped[list["PipelineRun"]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )


class Target(Base, TimestampMixin):
    __tablename__ = "targets"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"))

    gene_symbol: Mapped[str | None] = mapped_column(String(64), index=True)
    uniprot_id: Mapped[str | None] = mapped_column(String(32), index=True)
    organism: Mapped[str | None] = mapped_column(String(128))
    sequence: Mapped[str | None] = mapped_column(Text)
    # Open Targets disease/tractability, UniProt domain/family features, etc.
    annotations: Mapped[dict] = mapped_column(JSONDict, default=dict)
    provenance: Mapped[dict] = mapped_column(JSONDict, default=dict)

    project: Mapped["Project"] = relationship(back_populates="targets")
    structures: Mapped[list["Structure"]] = relationship(
        back_populates="target", cascade="all, delete-orphan"
    )
    assays: Mapped[list["AssayRecord"]] = relationship(
        back_populates="target", cascade="all, delete-orphan"
    )


class Structure(Base, TimestampMixin):
    __tablename__ = "structures"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    target_id: Mapped[str] = mapped_column(ForeignKey("targets.id", ondelete="CASCADE"))

    source: Mapped[StructureSource] = mapped_column(Enum(StructureSource))
    identifier: Mapped[str] = mapped_column(String(32))      # PDB id or UniProt (AFDB)
    title: Mapped[str | None] = mapped_column(String(512))
    resolution: Mapped[float | None] = mapped_column(Float)   # Å (RCSB)
    method: Mapped[str | None] = mapped_column(String(64))    # X-RAY, CRYO-EM, PREDICTED
    has_ligand: Mapped[bool] = mapped_column(Boolean, default=False)
    plddt_mean: Mapped[float | None] = mapped_column(Float)   # AlphaFold confidence

    # Artifact-store keys for raw + prepared coordinates (never blobbed in DB).
    raw_artifact_key: Mapped[str | None] = mapped_column(String(512))
    prepared_artifact_key: Mapped[str | None] = mapped_column(String(512))
    prep_meta: Mapped[dict] = mapped_column(JSONDict, default=dict)   # PDBFixer options/log
    provenance: Mapped[dict] = mapped_column(JSONDict, default=dict)

    target: Mapped["Target"] = relationship(back_populates="structures")
    pockets: Mapped[list["Pocket"]] = relationship(
        back_populates="structure", cascade="all, delete-orphan"
    )


class Pocket(Base, TimestampMixin):
    __tablename__ = "pockets"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    structure_id: Mapped[str] = mapped_column(
        ForeignKey("structures.id", ondelete="CASCADE")
    )

    rank: Mapped[int] = mapped_column(Integer, default=0)      # P2Rank ordering
    name: Mapped[str | None] = mapped_column(String(64))       # e.g. "pocket1"
    score: Mapped[float | None] = mapped_column(Float)
    probability: Mapped[float | None] = mapped_column(Float)
    center_x: Mapped[float | None] = mapped_column(Float)
    center_y: Mapped[float | None] = mapped_column(Float)
    center_z: Mapped[float | None] = mapped_column(Float)
    size_x: Mapped[float | None] = mapped_column(Float)
    size_y: Mapped[float | None] = mapped_column(Float)
    size_z: Mapped[float | None] = mapped_column(Float)
    residues: Mapped[list] = mapped_column(JSONList, default=list)  # contact residues
    source: Mapped[str] = mapped_column(String(32), default="p2rank")

    structure: Mapped["Structure"] = relationship(back_populates="pockets")


class Molecule(Base, TimestampMixin):
    __tablename__ = "molecules"
    __table_args__ = (
        UniqueConstraint("project_id", "inchikey", name="uq_project_inchikey"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"))

    name: Mapped[str | None] = mapped_column(String(255))
    smiles: Mapped[str] = mapped_column(Text, nullable=False)      # canonical (RDKit)
    inchikey: Mapped[str | None] = mapped_column(String(27), index=True)
    origin: Mapped[MoleculeOrigin] = mapped_column(
        Enum(MoleculeOrigin), default=MoleculeOrigin.uploaded
    )
    # RDKit descriptors (MW, cLogP, QED, SA, HBD/HBA, TPSA, PAINS/Brenk flags...)
    descriptors: Mapped[dict] = mapped_column(JSONDict, default=dict)
    svg_artifact_key: Mapped[str | None] = mapped_column(String(512))
    provenance: Mapped[dict] = mapped_column(JSONDict, default=dict)

    project: Mapped["Project"] = relationship(back_populates="molecules")
    scores: Mapped[list["MoleculeScore"]] = relationship(
        back_populates="molecule", cascade="all, delete-orphan"
    )
    assays: Mapped[list["AssayRecord"]] = relationship(back_populates="molecule")


class AssayRecord(Base, TimestampMixin):
    """A single experimental bioactivity point (ChEMBL / BindingDB)."""

    __tablename__ = "assay_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    target_id: Mapped[str] = mapped_column(ForeignKey("targets.id", ondelete="CASCADE"))
    molecule_id: Mapped[str | None] = mapped_column(
        ForeignKey("molecules.id", ondelete="SET NULL")
    )

    standard_type: Mapped[str | None] = mapped_column(String(32))   # Ki/Kd/IC50/EC50
    standard_value: Mapped[float | None] = mapped_column(Float)
    standard_units: Mapped[str | None] = mapped_column(String(32))
    pchembl_value: Mapped[float | None] = mapped_column(Float)
    relation: Mapped[str | None] = mapped_column(String(8))         # =, >, <
    assay_description: Mapped[str | None] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(32))                 # chembl/bindingdb
    source_id: Mapped[str | None] = mapped_column(String(64))       # activity id
    provenance: Mapped[dict] = mapped_column(JSONDict, default=dict)

    target: Mapped["Target"] = relationship(back_populates="assays")
    molecule: Mapped["Molecule | None"] = relationship(back_populates="assays")


class MoleculeScore(Base, TimestampMixin):
    """A computed score/property for a molecule from a specific tool run.

    Kept as flexible (molecule, tool, key)->value rows so new tools append
    without schema churn. Docking poses, ADMET endpoints, Chemprop predictions,
    ProLIF fingerprints, and MPO desirability all land here.
    """

    __tablename__ = "molecule_scores"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    molecule_id: Mapped[str] = mapped_column(
        ForeignKey("molecules.id", ondelete="CASCADE"), index=True
    )
    job_id: Mapped[str | None] = mapped_column(ForeignKey("jobs.id", ondelete="SET NULL"))
    pocket_id: Mapped[str | None] = mapped_column(
        ForeignKey("pockets.id", ondelete="SET NULL")
    )

    tool: Mapped[str] = mapped_column(String(64))        # vina/admet_ai/chemprop/prolif/mpo
    key: Mapped[str] = mapped_column(String(128))        # affinity_kcal_mol / hERG / QED...
    value_num: Mapped[float | None] = mapped_column(Float)
    value_json: Mapped[dict | None] = mapped_column(JSONDict)   # pose list, fp dict, etc.
    pose_artifact_key: Mapped[str | None] = mapped_column(String(512))  # docked .sdf

    molecule: Mapped["Molecule"] = relationship(back_populates="scores")


class PipelineRun(Base, TimestampMixin):
    __tablename__ = "pipeline_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"))

    name: Mapped[str] = mapped_column(String(255))
    status: Mapped[RunStatus] = mapped_column(Enum(RunStatus), default=RunStatus.draft)
    # Serialized DAG: {"nodes": [...], "edges": [...]} (React Flow compatible).
    dag: Mapped[dict] = mapped_column(JSONDict, default=dict)
    params: Mapped[dict] = mapped_column(JSONDict, default=dict)
    # Runtime bookkeeping: node statuses, current paused gate, etc.
    state: Mapped[dict] = mapped_column(JSONDict, default=dict)

    project: Mapped["Project"] = relationship(back_populates="pipeline_runs")
    jobs: Mapped[list["Job"]] = relationship(
        back_populates="run", cascade="all, delete-orphan"
    )


class Job(Base, TimestampMixin):
    """One tool invocation (a node execution). May be standalone or part of a run."""

    __tablename__ = "jobs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    run_id: Mapped[str | None] = mapped_column(
        ForeignKey("pipeline_runs.id", ondelete="CASCADE")
    )
    project_id: Mapped[str | None] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE")
    )
    molecule_id: Mapped[str | None] = mapped_column(
        ForeignKey("molecules.id", ondelete="SET NULL")
    )

    tool: Mapped[str] = mapped_column(String(64))         # adapter name
    node_id: Mapped[str | None] = mapped_column(String(64))  # DAG node id
    queue: Mapped[str] = mapped_column(String(32), default="chem")  # celery queue/env
    status: Mapped[JobStatus] = mapped_column(Enum(JobStatus), default=JobStatus.pending)
    gate_status: Mapped[GateStatus | None] = mapped_column(Enum(GateStatus))

    celery_task_id: Mapped[str | None] = mapped_column(String(64))
    params: Mapped[dict] = mapped_column(JSONDict, default=dict)
    result: Mapped[dict] = mapped_column(JSONDict, default=dict)
    error: Mapped[str | None] = mapped_column(Text)
    progress: Mapped[float] = mapped_column(Float, default=0.0)     # 0..1
    log_artifact_key: Mapped[str | None] = mapped_column(String(512))

    run: Mapped["PipelineRun | None"] = relationship(back_populates="jobs")
