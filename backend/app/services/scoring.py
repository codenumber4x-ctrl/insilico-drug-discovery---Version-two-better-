"""Molecule scoring + docking services.

Orchestrate the chem/dock adapters for a single molecule and persist results as
MoleculeScore rows (flexible (tool, key)->value), powering the Design Workspace
"Evaluate Analog" action and the Hit Triage table.
"""
from __future__ import annotations

import tempfile
from pathlib import Path

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.db.models import Molecule, MoleculeScore, Pocket, Structure
from app.services.artifact_store import artifact_store
from app.services.tool_invoker import run_adapter

# ADMET endpoints surfaced as numeric scores for triage filtering/charts.
ADMET_KEY_ENDPOINTS = [
    "hERG", "BBB_Martins", "AMES", "DILI", "Bioavailability_Ma",
    "CYP2D6_Veith", "CYP3A4_Veith", "Caco2_Wang", "Solubility_AqSolDB",
    "Clearance_Hepatocyte_AZ", "Lipophilicity_AstraZeneca",
]


def _set_score(db: Session, mol_id: str, tool: str, key: str, *,
               num: float | None = None, js: dict | None = None,
               pose_key: str | None = None, pocket_id: str | None = None) -> None:
    """Upsert a MoleculeScore row keyed by (molecule, tool, key, pocket)."""
    existing = db.query(MoleculeScore).filter_by(
        molecule_id=mol_id, tool=tool, key=key, pocket_id=pocket_id
    ).first()
    row = existing or MoleculeScore(
        molecule_id=mol_id, tool=tool, key=key, pocket_id=pocket_id
    )
    row.value_num = num
    row.value_json = js
    if pose_key is not None:
        row.pose_artifact_key = pose_key
    if existing is None:
        db.add(row)


class MoleculeScoringService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def score(self, mol: Molecule, *, run_rdkit: bool = True, run_admet: bool = True) -> dict:
        summary: dict = {"molecule_id": mol.id}

        if run_rdkit:
            res = run_adapter("rdkit_standardize", {"smiles": mol.smiles, "svg": False})
            if res["status"] == "ok":
                d = res["data"]["descriptors"]
                mol.descriptors = {**(mol.descriptors or {}), **d}
                for k in ("qed", "sa_score", "mw", "clogp", "tpsa"):
                    if d.get(k) is not None:
                        _set_score(self.db, mol.id, "rdkit", k, num=float(d[k]))
                _set_score(self.db, mol.id, "rdkit", "alerts",
                           num=float(d.get("n_alerts", 0)),
                           js={"alerts": d.get("pains_brenk_alerts", [])})
                summary["rdkit"] = {"qed": d.get("qed"), "sa_score": d.get("sa_score"),
                                    "n_alerts": d.get("n_alerts")}

        if run_admet:
            res = run_adapter("admet_ai", {"smiles": [mol.smiles]})
            if res["status"] == "ok":
                preds = res["data"]["predictions"].get(mol.smiles, {})
                _set_score(self.db, mol.id, "admet_ai", "all", js=preds)
                for ep in ADMET_KEY_ENDPOINTS:
                    if ep in preds and isinstance(preds[ep], (int, float)):
                        _set_score(self.db, mol.id, "admet_ai", ep, num=float(preds[ep]))
                summary["admet"] = {ep: preds.get(ep) for ep in ADMET_KEY_ENDPOINTS[:4]}

        self.db.commit()
        return summary


class DockingService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def dock(
        self,
        mol: Molecule,
        structure: Structure,
        pocket: Pocket,
        *,
        exhaustiveness: int = 8,
        run_prolif: bool = True,
    ) -> dict:
        if not structure.prepared_artifact_key:
            raise RuntimeError("Structure must be prepared before docking")
        receptor = str(artifact_store.local_path(structure.prepared_artifact_key))
        workdir = Path(tempfile.mkdtemp(prefix=f"of_dock_{mol.id[:8]}_"))

        dock = run_adapter(
            "vina",
            {
                "receptor_pdb_path": receptor,
                "ligand_smiles": mol.smiles,
                "center_x": pocket.center_x, "center_y": pocket.center_y,
                "center_z": pocket.center_z,
                "size_x": pocket.size_x or 22.5, "size_y": pocket.size_y or 22.5,
                "size_z": pocket.size_z or 22.5,
                "exhaustiveness": exhaustiveness,
            },
            workdir=workdir / "vina",
        )
        if dock["status"] != "ok":
            raise RuntimeError(f"Docking failed: {dock.get('error')}")

        # Persist pose SDF.
        pose_local = dock["artifacts"]["poses_sdf"]
        pose_key = artifact_store.key(
            "projects", mol.project_id, "molecules", mol.id, f"dock_{pocket.id}.sdf"
        )
        artifact_store.put_file(pose_key, pose_local)

        best = dock["data"]["best_affinity"]
        _set_score(self.db, mol.id, "vina", "affinity_kcal_mol",
                   num=best, js={"affinities": dock["data"]["affinities"]},
                   pose_key=pose_key, pocket_id=pocket.id)
        result = {"best_affinity": best, "pose_artifact_key": pose_key}

        if run_prolif:
            prolif = run_adapter(
                "prolif",
                {"receptor_pdb_path": receptor, "poses_sdf_path": pose_local, "pose_index": 0},
                workdir=workdir / "prolif",
            )
            if prolif["status"] == "ok":
                _set_score(self.db, mol.id, "prolif", "interactions",
                           js=prolif["data"], pocket_id=pocket.id)
                result["prolif"] = {
                    "n_interactions": prolif["data"]["n_interactions"],
                    "residues": prolif["data"]["residues"],
                    "by_type": prolif["data"]["by_type"],
                }

        self.db.commit()
        return result
