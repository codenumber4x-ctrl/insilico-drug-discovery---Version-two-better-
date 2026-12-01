"""/pipelines — pipeline run CRUD + Human Checkpoint gate decisions.

The DAG execution engine (topological runner with pause/resume) lands in
Milestone 4 (`app.services.pipeline_engine`). This router persists runs and
records gate decisions so the UI and engine share state.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import GateStatus, PipelineRun, Project, RunStatus
from app.db.session import get_db
from app.schemas.resources import (
    GateDecision,
    PipelineRunCreate,
    PipelineRunOut,
)

router = APIRouter(prefix="/projects/{project_id}/pipelines", tags=["pipelines"])


def _require_project(db: Session, project_id: str) -> Project:
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


@router.post("", response_model=PipelineRunOut, status_code=status.HTTP_201_CREATED)
def create_run(
    project_id: str, payload: PipelineRunCreate, db: Session = Depends(get_db)
) -> PipelineRun:
    _require_project(db, project_id)
    run = PipelineRun(
        project_id=project_id,
        name=payload.name,
        dag=payload.dag,
        params=payload.params,
        status=RunStatus.draft,
        state={"node_status": {}},
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    return run


@router.get("", response_model=list[PipelineRunOut])
def list_runs(project_id: str, db: Session = Depends(get_db)) -> list[PipelineRun]:
    _require_project(db, project_id)
    return list(
        db.scalars(
            select(PipelineRun)
            .where(PipelineRun.project_id == project_id)
            .order_by(PipelineRun.created_at.desc())
        )
    )


@router.get("/{run_id}", response_model=PipelineRunOut)
def get_run(project_id: str, run_id: str, db: Session = Depends(get_db)) -> PipelineRun:
    run = db.get(PipelineRun, run_id)
    if run is None or run.project_id != project_id:
        raise HTTPException(status_code=404, detail="Run not found")
    return run


@router.post("/{run_id}/start", response_model=PipelineRunOut)
def start_run(project_id: str, run_id: str, db: Session = Depends(get_db)) -> PipelineRun:
    run = db.get(PipelineRun, run_id)
    if run is None or run.project_id != project_id:
        raise HTTPException(status_code=404, detail="Run not found")
    # Engine kickoff is wired in M4; here we transition state so the UI reacts.
    run.status = RunStatus.running
    db.commit()
    db.refresh(run)
    return run


@router.post("/{run_id}/gate", response_model=PipelineRunOut)
def gate_decision(
    project_id: str, run_id: str, decision: GateDecision, db: Session = Depends(get_db)
) -> PipelineRun:
    """Record a Human Checkpoint decision; engine resumes downstream stages."""
    run = db.get(PipelineRun, run_id)
    if run is None or run.project_id != project_id:
        raise HTTPException(status_code=404, detail="Run not found")

    state = dict(run.state or {})
    gates = dict(state.get("gates", {}))
    gates[decision.node_id] = {
        "status": GateStatus.approved.value,
        "approved": decision.approved_molecule_ids,
        "rejected": decision.rejected_molecule_ids,
        "note": decision.note,
    }
    state["gates"] = gates
    run.state = state
    # If paused at this gate, flip back to running for the engine to continue.
    if run.status == RunStatus.paused:
        run.status = RunStatus.running
    db.commit()
    db.refresh(run)
    return run
