"""/targets — target creation + structure/pocket listing.

Connector-backed resolution (Open Targets, UniProt, RCSB, AlphaFold, ChEMBL,
BindingDB) is wired in Milestone 2. This router persists targets and exposes
their structures/pockets; the `resolve` endpoint is the hook connectors fill.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.connectors import rcsb_pdb
from app.db.models import Project, Structure, StructureSource, Target
from app.db.session import get_db
from app.schemas.resources import (
    PocketOut,
    StructureOut,
    TargetCreate,
    TargetOut,
)
from app.db.models import AssayRecord
from app.services.artifact_store import artifact_store
from app.services.bioactivity import BioactivityIngestService
from app.services.structure_prep import StructurePrepService
from app.services.target_resolver import TargetResolveService

router = APIRouter(prefix="/projects/{project_id}/targets", tags=["targets"])


def _require_project(db: Session, project_id: str) -> Project:
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


@router.post("", response_model=TargetOut, status_code=status.HTTP_201_CREATED)
def create_target(
    project_id: str,
    payload: TargetCreate,
    resolve: bool = Query(True, description="Run connectors to populate the target."),
    db: Session = Depends(get_db),
) -> Target:
    """Create a target. With ``resolve=true`` (default), connectors populate
    sequence/annotations/structures (UniProt + Open Targets + RCSB + AlphaFold).
    """
    _require_project(db, project_id)
    if not any([payload.gene_symbol, payload.uniprot_id, payload.pdb_id]):
        raise HTTPException(
            status_code=422,
            detail="Provide at least one of gene_symbol, uniprot_id, pdb_id.",
        )

    if resolve:
        try:
            return TargetResolveService(db).resolve(
                project_id,
                gene_symbol=payload.gene_symbol,
                uniprot_id=payload.uniprot_id,
                pdb_id=payload.pdb_id,
            )
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(
                status_code=502, detail=f"Target resolution failed: {exc}"
            ) from exc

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


@router.post("/{target_id}/structures/{structure_id}/prepare")
def prepare_structure(
    project_id: str,
    target_id: str,
    structure_id: str,
    ph: float = Query(7.4),
    keep_water: bool = Query(False),
    run_pockets: bool = Query(True),
    db: Session = Depends(get_db),
) -> dict:
    """One-click PDBFixer prep + P2Rank pocket detection (runs in dock env)."""
    structure = db.get(Structure, structure_id)
    if structure is None or structure.target_id != target_id:
        raise HTTPException(status_code=404, detail="Structure not found")
    try:
        return StructurePrepService(db).prepare(
            structure, project_id, ph=ph, keep_water=keep_water, run_pockets=run_pockets
        )
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"Prep failed: {exc}") from exc


@router.get("/{target_id}/structures/{structure_id}/coordinates")
def get_coordinates(
    project_id: str, target_id: str, structure_id: str, db: Session = Depends(get_db)
):
    """Lazily download + cache raw coordinates (PDB) for a structure (for Mol*)."""
    structure = db.get(Structure, structure_id)
    if structure is None or structure.target_id != target_id:
        raise HTTPException(status_code=404, detail="Structure not found")

    key = structure.raw_artifact_key or artifact_store.key(
        "projects", project_id, "structures", structure.id, "raw.pdb"
    )
    if not artifact_store.exists(key):
        try:
            if structure.source == StructureSource.alphafold:
                url = (structure.prep_meta or {}).get("pdb_url")
                from app.connectors.base import http_get

                data = http_get(url).content if url else b""
            else:
                data = rcsb_pdb.download_structure(structure.identifier)
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=502, detail=f"Download failed: {exc}") from exc
        if not data:
            raise HTTPException(status_code=404, detail="No coordinates available")
        artifact_store.write_bytes(key, data)
        structure.raw_artifact_key = key
        db.commit()

    return Response(artifact_store.read_bytes(key), media_type="chemical/x-pdb")


@router.post("/{target_id}/bioactivities")
def ingest_bioactivities(
    project_id: str,
    target_id: str,
    use_chembl: bool = Query(True),
    use_bindingdb: bool = Query(True),
    limit_per_source: int = Query(300, ge=1, le=2000),
    db: Session = Depends(get_db),
) -> dict:
    """Ingest ChEMBL + BindingDB actives for this target (molecules + assays)."""
    target = db.get(Target, target_id)
    if target is None or target.project_id != project_id:
        raise HTTPException(status_code=404, detail="Target not found")
    try:
        return BioactivityIngestService(db).ingest(
            target,
            use_chembl=use_chembl,
            use_bindingdb=use_bindingdb,
            limit_per_source=limit_per_source,
        )
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=f"Ingestion failed: {exc}") from exc


@router.get("/{target_id}/bioactivities")
def list_bioactivities(
    project_id: str, target_id: str, limit: int = Query(500, le=5000),
    db: Session = Depends(get_db),
) -> list[dict]:
    target = db.get(Target, target_id)
    if target is None or target.project_id != project_id:
        raise HTTPException(status_code=404, detail="Target not found")
    rows = db.scalars(
        select(AssayRecord).where(AssayRecord.target_id == target_id).limit(limit)
    )
    return [
        {
            "id": r.id,
            "molecule_id": r.molecule_id,
            "standard_type": r.standard_type,
            "standard_value": r.standard_value,
            "standard_units": r.standard_units,
            "pchembl_value": r.pchembl_value,
            "relation": r.relation,
            "source": r.source,
        }
        for r in rows
    ]
