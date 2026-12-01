"""/targets — target creation + structure/pocket listing.

Connector-backed resolution (Open Targets, UniProt, RCSB, AlphaFold, ChEMBL,
BindingDB) is wired in Milestone 2. This router persists targets and exposes
their structures/pockets; the `resolve` endpoint is the hook connectors fill.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Project, Structure, Target
from app.db.session import get_db
from app.schemas.resources import (
    PocketOut,
    StructureOut,
    TargetCreate,
    TargetOut,
)

router = APIRouter(prefix="/projects/{project_id}/targets", tags=["targets"])


def _require_project(db: Session, project_id: str) -> Project:
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


@router.post("", response_model=TargetOut, status_code=status.HTTP_201_CREATED)
def create_target(
    project_id: str, payload: TargetCreate, db: Session = Depends(get_db)
) -> Target:
    _require_project(db, project_id)
    if not any([payload.gene_symbol, payload.uniprot_id, payload.pdb_id]):
        raise HTTPException(
            status_code=422,
            detail="Provide at least one of gene_symbol, uniprot_id, pdb_id.",
        )
    target = Target(
        project_id=project_id,
        gene_symbol=payload.gene_symbol,
        uniprot_id=payload.uniprot_id,
        annotations={"seed_pdb_id": payload.pdb_id} if payload.pdb_id else {},
    )
    db.add(target)
    db.commit()
    db.refresh(target)
    return target


@router.get("", response_model=list[TargetOut])
def list_targets(project_id: str, db: Session = Depends(get_db)) -> list[Target]:
    _require_project(db, project_id)
    return list(
        db.scalars(select(Target).where(Target.project_id == project_id))
    )


@router.get("/{target_id}", response_model=TargetOut)
def get_target(project_id: str, target_id: str, db: Session = Depends(get_db)) -> Target:
    target = db.get(Target, target_id)
    if target is None or target.project_id != project_id:
        raise HTTPException(status_code=404, detail="Target not found")
    return target


@router.get("/{target_id}/structures", response_model=list[StructureOut])
def list_structures(project_id: str, target_id: str, db: Session = Depends(get_db)):
    target = db.get(Target, target_id)
    if target is None or target.project_id != project_id:
        raise HTTPException(status_code=404, detail="Target not found")
    return target.structures


@router.get("/{target_id}/structures/{structure_id}/pockets", response_model=list[PocketOut])
def list_pockets(project_id: str, target_id: str, structure_id: str, db: Session = Depends(get_db)):
    structure = db.get(Structure, structure_id)
    if structure is None or structure.target_id != target_id:
        raise HTTPException(status_code=404, detail="Structure not found")
    return structure.pockets
