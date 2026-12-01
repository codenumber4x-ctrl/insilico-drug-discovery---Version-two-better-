"""/triage — flattened molecule + scores + MPO view for the Hit Triage table."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Molecule, MoleculeScore, Project
from app.db.session import get_db
from app.services.mpo_scoring import MPOConfig, mpo_score

router = APIRouter(prefix="/projects/{project_id}/triage", tags=["triage"])

# ADMET keys surfaced in the triage table.
_ADMET_KEYS = ["hERG", "BBB_Martins", "AMES", "DILI"]


@router.get("")
def triage_table(project_id: str, db: Session = Depends(get_db)) -> list[dict]:
    """One row per molecule with descriptors, best docking affinity, key ADMET,
    ProLIF residue summary, and the computed MPO desirability score.
    """
    if db.get(Project, project_id) is None:
        raise HTTPException(status_code=404, detail="Project not found")

    mols = list(
        db.scalars(select(Molecule).where(Molecule.project_id == project_id))
    )
    rows = []
    cfg = MPOConfig()
    for m in mols:
        scores = list(db.scalars(select(MoleculeScore).where(MoleculeScore.molecule_id == m.id)))
        by_key = {}
        best_affinity = None
        prolif_residues: list[str] = []
        synth_solved = None
        for s in scores:
            if s.tool == "vina" and s.key == "affinity_kcal_mol" and s.value_num is not None:
                best_affinity = s.value_num if best_affinity is None else min(best_affinity, s.value_num)
            elif s.tool == "prolif" and s.key == "interactions" and s.value_json:
                prolif_residues = s.value_json.get("residues", [])
            elif s.tool == "admet_ai" and s.value_num is not None:
                by_key[s.key] = s.value_num
            elif s.tool == "rdkit" and s.value_num is not None:
                by_key[s.key] = s.value_num
            elif s.tool == "aizynthfinder" and s.key == "is_solved":
                synth_solved = bool(s.value_num)

        d = m.descriptors or {}
        props = {
            "qed": d.get("qed") if d.get("qed") is not None else by_key.get("qed"),
            "sa_score": by_key.get("sa_score"),
            "affinity_kcal_mol": best_affinity,
            **{k: by_key.get(k) for k in _ADMET_KEYS if by_key.get(k) is not None},
        }
        mpo = mpo_score({k: v for k, v in props.items() if v is not None}, cfg)

        rows.append({
            "id": m.id,
            "name": m.name,
            "smiles": m.smiles,
            "inchikey": m.inchikey,
            "origin": m.origin.value if hasattr(m.origin, "value") else m.origin,
            "mw": d.get("mw"),
            "clogp": d.get("clogp"),
            "qed": props["qed"],
            "sa_score": props["sa_score"],
            "affinity_kcal_mol": best_affinity,
            "admet": {k: by_key.get(k) for k in _ADMET_KEYS},
            "prolif_residues": prolif_residues,
            "synth_solved": synth_solved,
            "mpo": mpo["mpo"],
            "desirabilities": mpo["desirabilities"],
        })
    # Sort best MPO first (None last).
    rows.sort(key=lambda r: (r["mpo"] is None, -(r["mpo"] or 0)))
    return rows
