"""Docking-env adapters: receptor prep (PDBFixer) + pocket detection (P2Rank).

Runs in the ``openforge-dock`` micromamba env. Adapters operate purely on a
``workdir`` and return result dicts with file paths (relative to workdir), so
they stay decoupled from the API/DB — the Celery reporter registers artifacts.

Vina/Meeko docking + ProLIF fingerprints are added in Milestone 3
(:mod:`workers.dock_adapter` is extended there).
"""
from __future__ import annotations

import csv
import os
from pathlib import Path

from pydantic import BaseModel

from workers.common.base import BaseToolAdapter, ToolExecutionError, run_subprocess

# Heteroatoms stripped during prep unless explicitly kept.
_STD_AA = {
    "ALA", "ARG", "ASN", "ASP", "CYS", "GLN", "GLU", "GLY", "HIS", "ILE",
    "LEU", "LYS", "MET", "PHE", "PRO", "SER", "THR", "TRP", "TYR", "VAL",
}


# ---------------------------------------------------------------- PDBFixer
class PDBFixerInput(BaseModel):
    pdb_text: str | None = None
    pdb_path: str | None = None
    remove_heterogens: bool = True
    keep_water: bool = False
    keep_ligand_resnames: list[str] = []   # catalytic cofactors to retain
    add_missing_residues: bool = False     # off by default (laptop-fast)
    add_missing_atoms: bool = True
    ph: float = 7.4


class PDBFixerAdapter(BaseToolAdapter[PDBFixerInput]):
    name = "pdbfixer"
    env = "dock"
    input_model = PDBFixerInput

    def run_in_isolated_env(self, data: PDBFixerInput, workdir: Path) -> dict:
        from openmm.app import PDBFile
        from pdbfixer import PDBFixer

        if data.pdb_text:
            src = workdir / "input.pdb"
            src.write_text(data.pdb_text)
        elif data.pdb_path:
            src = Path(data.pdb_path)
        else:
            raise ToolExecutionError("PDBFixer requires pdb_text or pdb_path")

        fixer = PDBFixer(filename=str(src))
        if data.add_missing_residues:
            fixer.findMissingResidues()
        else:
            fixer.missingResidues = {}
        fixer.findNonstandardResidues()
        fixer.replaceNonstandardResidues()

        if data.remove_heterogens:
            # keepWater=False removes waters; we re-add kept ligands below if needed.
            fixer.removeHeterogens(keepWater=data.keep_water)

        fixer.findMissingAtoms()
        if data.add_missing_atoms:
            fixer.addMissingAtoms()
        fixer.addMissingHydrogens(data.ph)

        out = workdir / "prepared.pdb"
        with open(out, "w") as fh:
            PDBFile.writeFile(fixer.topology, fixer.positions, fh, keepIds=True)

        n_atoms = fixer.topology.getNumAtoms()
        n_res = fixer.topology.getNumResidues()
        return {"prepared_pdb": str(out), "n_atoms": n_atoms, "n_residues": n_res}

    def parse_artifacts(self, raw: dict, data: PDBFixerInput, workdir: Path) -> dict:
        return {
            "data": {"n_atoms": raw["n_atoms"], "n_residues": raw["n_residues"], "ph": data.ph},
            "artifacts": {"prepared_pdb": raw["prepared_pdb"]},
        }


# ---------------------------------------------------------------- P2Rank
class P2RankInput(BaseModel):
    pdb_path: str
    p2rank_home: str | None = None    # falls back to OPENFORGE_P2RANK_HOME
    box_padding: float = 8.0          # Å padding -> docking box size from pocket


class P2RankAdapter(BaseToolAdapter[P2RankInput]):
    name = "p2rank"
    env = "dock"
    input_model = P2RankInput

    def _prank(self, home: str) -> str:
        exe = Path(home) / "prank"
        if not exe.exists():
            raise ToolExecutionError(f"P2Rank not found at {exe}")
        return str(exe)

    def run_in_isolated_env(self, data: P2RankInput, workdir: Path) -> dict:
        home = data.p2rank_home or os.environ.get("OPENFORGE_P2RANK_HOME")
        if not home:
            raise ToolExecutionError("p2rank_home or OPENFORGE_P2RANK_HOME required")
        out_dir = workdir / "p2rank_out"
        out_dir.mkdir(exist_ok=True)
        run_subprocess(
            [self._prank(home), "predict", "-f", data.pdb_path, "-o", str(out_dir)],
            timeout=600,
        )
        stem = Path(data.pdb_path).name
        pred_csv = out_dir / f"{stem}_predictions.csv"
        if not pred_csv.exists():
            matches = list(out_dir.glob("*_predictions.csv"))
            if not matches:
                raise ToolExecutionError("P2Rank produced no predictions CSV")
            pred_csv = matches[0]
        return {"csv": str(pred_csv), "padding": data.box_padding}

    def parse_artifacts(self, raw: dict, data: P2RankInput, workdir: Path) -> dict:
        pockets = []
        with open(raw["csv"], newline="") as fh:
            reader = csv.DictReader(fh, skipinitialspace=True)
            reader.fieldnames = [f.strip() for f in (reader.fieldnames or [])]
            for row in reader:
                row = {k.strip(): (v.strip() if isinstance(v, str) else v) for k, v in row.items()}
                try:
                    cx, cy, cz = float(row["center_x"]), float(row["center_y"]), float(row["center_z"])
                except (KeyError, ValueError):
                    continue
                residues = (row.get("residue_ids") or "").split()
                pad = raw["padding"] * 2
                pockets.append({
                    "name": row.get("name"),
                    "rank": int(float(row.get("rank", 0) or 0)),
                    "score": float(row.get("score", 0) or 0),
                    "probability": float(row.get("probability", 0) or 0),
                    "center_x": cx, "center_y": cy, "center_z": cz,
                    # heuristic cubic box sized from padding (refined per-pocket later)
                    "size_x": 20.0 + pad, "size_y": 20.0 + pad, "size_z": 20.0 + pad,
                    "residues": residues,
                })
        pockets.sort(key=lambda p: p["rank"])
        return {
            "data": {"n_pockets": len(pockets), "pockets": pockets},
            "artifacts": {"predictions_csv": raw["csv"]},
        }
