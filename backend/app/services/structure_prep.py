"""StructurePrepService — PDBFixer prep + P2Rank pockets, persisted.

Orchestrates the dock-env adapters (via :mod:`app.services.tool_invoker`) and
writes the prepared structure to the ArtifactStore and pockets to the DB. This
is the backend behind Target Studio's one-click "Prep + Find Pockets".
"""
from __future__ import annotations

import tempfile
from pathlib import Path

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.connectors import rcsb_pdb
from app.connectors.base import http_get
from app.db.models import Pocket, Structure, StructureSource
from app.services.artifact_store import artifact_store
from app.services.tool_invoker import run_adapter


class StructurePrepService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def _ensure_raw(self, structure: Structure, project_id: str) -> Path:
        key = structure.raw_artifact_key or artifact_store.key(
            "projects", project_id, "structures", structure.id, "raw.pdb"
        )
        if not artifact_store.exists(key):
            if structure.source == StructureSource.alphafold:
                url = (structure.prep_meta or {}).get("pdb_url")
                data = http_get(url).content if url else b""
            else:
                data = rcsb_pdb.download_structure(structure.identifier)
            if not data:
                raise RuntimeError("No coordinates available to prepare")
            artifact_store.write_bytes(key, data)
            structure.raw_artifact_key = key
            self.db.commit()
        return artifact_store.local_path(key)

    def prepare(
        self,
        structure: Structure,
        project_id: str,
        *,
        ph: float = 7.4,
        keep_water: bool = False,
        run_pockets: bool = True,
    ) -> dict:
        raw_path = self._ensure_raw(structure, project_id)
        workdir = Path(tempfile.mkdtemp(prefix=f"of_prep_{structure.id[:8]}_"))

        # 1) PDBFixer prep
        fix = run_adapter(
            "pdbfixer",
            {"pdb_path": str(raw_path), "remove_heterogens": True,
             "keep_water": keep_water, "ph": ph, "add_missing_atoms": True},
            workdir=workdir / "fix",
        )
        if fix.get("status") == "failed":
            raise RuntimeError(f"PDBFixer failed: {fix.get('error')}")
        prepared_local = fix["artifacts"]["prepared_pdb"]

        prep_key = artifact_store.key(
            "projects", project_id, "structures", structure.id, "prepared.pdb"
        )
        artifact_store.put_file(prep_key, prepared_local)
        structure.prepared_artifact_key = prep_key
        structure.prep_meta = {
            **(structure.prep_meta or {}),
            "pdbfixer": fix.get("data", {}),
            "ph": ph,
        }

        result = {"prepared_artifact_key": prep_key, "pdbfixer": fix.get("data", {})}

        # 2) P2Rank pockets
        if run_pockets:
            pk = run_adapter(
                "p2rank", {"pdb_path": prepared_local}, workdir=workdir / "pockets"
            )
            if pk.get("status") == "failed":
                raise RuntimeError(f"P2Rank failed: {pk.get('error')}")
            pockets = pk.get("data", {}).get("pockets", [])

            # Replace existing pockets for this structure.
            self.db.execute(delete(Pocket).where(Pocket.structure_id == structure.id))
            for p in pockets:
                self.db.add(
                    Pocket(
                        structure_id=structure.id,
                        rank=p.get("rank", 0),
                        name=p.get("name"),
                        score=p.get("score"),
                        probability=p.get("probability"),
                        center_x=p.get("center_x"), center_y=p.get("center_y"),
                        center_z=p.get("center_z"),
                        size_x=p.get("size_x"), size_y=p.get("size_y"),
                        size_z=p.get("size_z"),
                        residues=p.get("residues", []),
                        source="p2rank",
                    )
                )
            result["n_pockets"] = len(pockets)

        self.db.commit()
        self.db.refresh(structure)
        return result
