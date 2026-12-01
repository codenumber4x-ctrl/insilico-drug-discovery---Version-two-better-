"""/molecules — molecule ingestion with lightweight RDKit standardization.

Deduplicates by canonical InChIKey within a project. Heavy scoring (ADMET,
Chemprop, docking) is delegated to workers and attached as MoleculeScore rows.
"""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Molecule, Project
from app.db.session import get_db
from app.schemas.resources import (
    MoleculeBatchCreate,
    MoleculeCreate,
    MoleculeOut,
    MoleculeScoreOut,
)
from app.services import chem_lite
from app.services.artifact_store import artifact_store

router = APIRouter(prefix="/projects/{project_id}/molecules", tags=["molecules"])


def _require_project(db: Session, project_id: str) -> Project:
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


def _ingest_one(db: Session, project_id: str, smiles: str, name: str | None, origin) -> Molecule:
    std = chem_lite.standardize(smiles)
    if std is None:
        raise HTTPException(status_code=422, detail=f"Invalid SMILES: {smiles!r}")

    canonical, inchikey = std["smiles"], std["inchikey"]

    # Dedup by InChIKey within project (only when we could compute one).
    if inchikey:
        existing = db.scalar(
            select(Molecule).where(
                Molecule.project_id == project_id, Molecule.inchikey == inchikey
            )
        )
        if existing is not None:
            return existing

    mol = Molecule(
        project_id=project_id,
        name=name,
        smiles=canonical,
        inchikey=inchikey,
        origin=origin,
        descriptors=chem_lite.descriptors(canonical),
        provenance={"ingested_at": datetime.now(timezone.utc).isoformat()},
    )
    db.add(mol)
    db.flush()  # assign id

    svg = chem_lite.to_svg(canonical)
    if svg:
        key = artifact_store.key("projects", project_id, "molecules", mol.id, "depiction.svg")
        artifact_store.write_text(key, svg)
        mol.svg_artifact_key = key

    return mol


@router.post("", response_model=MoleculeOut, status_code=status.HTTP_201_CREATED)
def create_molecule(
    project_id: str, payload: MoleculeCreate, db: Session = Depends(get_db)
) -> Molecule:
    _require_project(db, project_id)
    mol = _ingest_one(db, project_id, payload.smiles, payload.name, payload.origin)
    db.commit()
    db.refresh(mol)
    return mol


@router.post("/batch", response_model=list[MoleculeOut], status_code=status.HTTP_201_CREATED)
def create_molecules_batch(
    project_id: str, payload: MoleculeBatchCreate, db: Session = Depends(get_db)
) -> list[Molecule]:
    _require_project(db, project_id)
    out: list[Molecule] = []
    for smi in payload.smiles_list:
        try:
            out.append(_ingest_one(db, project_id, smi, None, payload.origin))
        except HTTPException:
            continue  # skip invalid, keep batch resilient
    db.commit()
    for m in out:
        db.refresh(m)
    return out


@router.get("", response_model=list[MoleculeOut])
def list_molecules(project_id: str, db: Session = Depends(get_db)) -> list[Molecule]:
    _require_project(db, project_id)
    return list(
        db.scalars(
            select(Molecule)
            .where(Molecule.project_id == project_id)
            .order_by(Molecule.created_at.desc())
        )
    )


@router.get("/{molecule_id}", response_model=MoleculeOut)
def get_molecule(project_id: str, molecule_id: str, db: Session = Depends(get_db)) -> Molecule:
    mol = db.get(Molecule, molecule_id)
    if mol is None or mol.project_id != project_id:
        raise HTTPException(status_code=404, detail="Molecule not found")
    return mol


@router.get("/{molecule_id}/scores", response_model=list[MoleculeScoreOut])
def get_molecule_scores(project_id: str, molecule_id: str, db: Session = Depends(get_db)):
    mol = db.get(Molecule, molecule_id)
    if mol is None or mol.project_id != project_id:
        raise HTTPException(status_code=404, detail="Molecule not found")
    return mol.scores


@router.get("/{molecule_id}/svg")
def get_molecule_svg(project_id: str, molecule_id: str, db: Session = Depends(get_db)):
    from fastapi.responses import Response

    mol = db.get(Molecule, molecule_id)
    if mol is None or mol.project_id != project_id:
        raise HTTPException(status_code=404, detail="Molecule not found")
    if not mol.svg_artifact_key or not artifact_store.exists(mol.svg_artifact_key):
        raise HTTPException(status_code=404, detail="No depiction available")
    return Response(artifact_store.read_text(mol.svg_artifact_key), media_type="image/svg+xml")
