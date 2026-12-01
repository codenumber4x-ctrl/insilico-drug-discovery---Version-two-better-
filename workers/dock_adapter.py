"""Docking-env adapters: receptor prep (PDBFixer) + pocket detection (P2Rank).

Runs in the ``openforge-dock`` micromamba env. Adapters operate purely on a
``workdir`` and return result dicts with file paths (relative to workdir), so
they stay decoupled from the API/DB — the Celery reporter registers artifacts.

Vina/Meeko docking + ProLIF fingerprints are added in Milestone 3
(:mod:`workers.dock_adapter` is extended there).
"""
from __future__ import annotations

import csv
import glob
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


# ---------------------------------------------------------------- Vina docking
class VinaInput(BaseModel):
    receptor_pdb_path: str                 # prepared protein (no ligand/solvent)
    ligand_smiles: str | None = None
    ligand_sdf_path: str | None = None     # 3D ligand (overrides smiles)
    center_x: float
    center_y: float
    center_z: float
    size_x: float = 22.5
    size_y: float = 22.5
    size_z: float = 22.5
    exhaustiveness: int = 8                 # 8 = fast laptop default
    n_poses: int = 9
    seed: int = 42


def _embed_ligand(smiles: str):
    """SMILES -> RDKit mol with Hs + a single ETKDGv3 3D conformer."""
    from rdkit import Chem
    from rdkit.Chem import AllChem

    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        raise ToolExecutionError(f"Invalid ligand SMILES: {smiles!r}")
    mol = Chem.AddHs(mol)
    params = AllChem.ETKDGv3()
    params.randomSeed = 42
    if AllChem.EmbedMolecule(mol, params) != 0:
        raise ToolExecutionError("3D embedding failed for ligand")
    AllChem.MMFFOptimizeMolecule(mol)
    return mol


class VinaAdapter(BaseToolAdapter[VinaInput]):
    name = "vina"
    env = "dock"
    input_model = VinaInput

    @staticmethod
    def _clean_receptor_pdb(src: str, workdir: Path) -> str:
        """Meeko-friendly receptor PDB: drop hydrogens + terminal OXT atoms.

        Meeko re-protonates and types the receptor itself; PDBFixer's added
        C-terminal OXT atoms break Meeko's per-residue template matching
        (over-valent carboxylate O), so we strip them. Termini far from the
        pocket are irrelevant to docking.
        """
        out = workdir / "receptor_clean.pdb"
        keep = []
        for line in Path(src).read_text().splitlines():
            if line.startswith(("ATOM", "HETATM")):
                atom_name = line[12:16].strip()
                element = line[76:78].strip()
                if atom_name == "OXT":
                    continue
                if element == "H" or atom_name.startswith("H"):
                    continue
            keep.append(line)
        out.write_text("\n".join(keep) + "\n")
        return str(out)

    def _prepare_receptor(self, data: VinaInput, workdir: Path) -> str:
        base = workdir / "receptor"
        clean_pdb = self._clean_receptor_pdb(data.receptor_pdb_path, workdir)
        run_subprocess(
            [
                "mk_prepare_receptor.py",
                "--read_pdb", clean_pdb,
                "-o", str(base),
                "-p",
                "--box_center", str(data.center_x), str(data.center_y), str(data.center_z),
                "--box_size", str(data.size_x), str(data.size_y), str(data.size_z),
                "--default_altloc", "A",   # pick one conformation at alt-loc sites
                "-a",                       # tolerate incomplete residues
            ],
            timeout=300,
        )
        candidates = (
            glob.glob(str(workdir / "receptor*_rigid.pdbqt"))
            + glob.glob(str(workdir / "receptor.pdbqt"))
            + glob.glob(str(workdir / "receptor*.pdbqt"))
        )
        if not candidates:
            raise ToolExecutionError("Receptor PDBQT not produced by Meeko")
        return candidates[0]

    def _ligand_pdbqt(self, data: VinaInput, workdir: Path) -> str:
        from meeko import MoleculePreparation, PDBQTWriterLegacy
        from rdkit import Chem

        if data.ligand_sdf_path:
            mol = next(Chem.SDMolSupplier(data.ligand_sdf_path, removeHs=False))
            if mol is None:
                raise ToolExecutionError("Could not read ligand SDF")
            mol = Chem.AddHs(mol, addCoords=True)
        elif data.ligand_smiles:
            mol = _embed_ligand(data.ligand_smiles)
        else:
            raise ToolExecutionError("Vina requires ligand_smiles or ligand_sdf_path")

        prep = MoleculePreparation()
        setups = prep.prepare(mol)
        pdbqt_string, is_ok, err = PDBQTWriterLegacy.write_string(setups[0])
        if not is_ok:
            raise ToolExecutionError(f"Meeko ligand PDBQT failed: {err}")
        return pdbqt_string

    def run_in_isolated_env(self, data: VinaInput, workdir: Path) -> dict:
        from vina import Vina

        receptor_pdbqt = self._prepare_receptor(data, workdir)
        ligand_pdbqt = self._ligand_pdbqt(data, workdir)

        v = Vina(sf_name="vina", seed=data.seed, verbosity=0)
        v.set_receptor(receptor_pdbqt)
        v.set_ligand_from_string(ligand_pdbqt)
        v.compute_vina_maps(
            center=[data.center_x, data.center_y, data.center_z],
            box_size=[data.size_x, data.size_y, data.size_z],
        )
        v.dock(exhaustiveness=data.exhaustiveness, n_poses=data.n_poses)

        poses_pdbqt = v.poses(n_poses=data.n_poses)
        energies = v.energies(n_poses=data.n_poses)
        # First column of each row is the total affinity (kcal/mol).
        affinities = [float(row[0]) for row in energies]

        poses_pdbqt_path = workdir / "poses.pdbqt"
        poses_pdbqt_path.write_text(poses_pdbqt)

        # Reconstruct SDF poses via Meeko.
        sdf_path = self._poses_to_sdf(poses_pdbqt, workdir)
        return {
            "sdf": str(sdf_path),
            "poses_pdbqt": str(poses_pdbqt_path),
            "affinities": affinities,
            "best_affinity": affinities[0] if affinities else None,
        }

    def _poses_to_sdf(self, poses_pdbqt: str, workdir: Path) -> Path:
        from meeko import PDBQTMolecule, RDKitMolCreate
        from rdkit import Chem

        sdf_path = workdir / "poses.sdf"
        pmol = PDBQTMolecule(poses_pdbqt, is_dlg=False, skip_typing=True)
        rdmols = RDKitMolCreate.from_pdbqt_mol(pmol)
        writer = Chem.SDWriter(str(sdf_path))
        for m in rdmols:
            if m is not None:
                writer.write(m)
        writer.close()
        return sdf_path

    def parse_artifacts(self, raw: dict, data: VinaInput, workdir: Path) -> dict:
        return {
            "data": {
                "best_affinity": raw["best_affinity"],
                "affinities": raw["affinities"],
                "n_poses": len(raw["affinities"]),
            },
            "artifacts": {"poses_sdf": raw["sdf"], "poses_pdbqt": raw["poses_pdbqt"]},
        }


# ---------------------------------------------------------------- ProLIF
class ProLIFInput(BaseModel):
    receptor_pdb_path: str
    poses_sdf_path: str
    pose_index: int = 0          # which pose to fingerprint (0 = best)


class ProLIFAdapter(BaseToolAdapter[ProLIFInput]):
    name = "prolif"
    env = "dock"
    input_model = ProLIFInput

    @staticmethod
    def _clean_protein_pdb(src: str, workdir: Path) -> str:
        """Strip terminal OXT atoms, which break MDAnalysis bond guessing."""
        out = workdir / "prolif_protein.pdb"
        keep = [
            line for line in Path(src).read_text().splitlines()
            if not (line.startswith(("ATOM", "HETATM")) and line[12:16].strip() == "OXT")
        ]
        out.write_text("\n".join(keep) + "\n")
        return str(out)

    def run_in_isolated_env(self, data: ProLIFInput, workdir: Path) -> dict:
        import MDAnalysis as mda
        import prolif as plf
        from rdkit import Chem

        supplier = list(Chem.SDMolSupplier(data.poses_sdf_path, removeHs=False))
        poses = [m for m in supplier if m is not None]
        if not poses:
            raise ToolExecutionError("No valid poses in SDF")
        idx = min(data.pose_index, len(poses) - 1)
        lig_mol = plf.Molecule.from_rdkit(poses[idx])

        clean_pdb = self._clean_protein_pdb(data.receptor_pdb_path, workdir)
        # guess_bonds=True: protonated protein has no CONECT; infer from geometry.
        protein = mda.Universe(clean_pdb, guess_bonds=True)
        prot_mol = plf.Molecule.from_mda(protein)

        fp = plf.Fingerprint()
        fp.run_from_iterable([lig_mol], prot_mol, progress=False)
        df = fp.to_dataframe()

        interactions = []
        for col in df.columns:
            # columns are (ligand_resid, protein_resid, interaction_type)
            try:
                _, prot_res, itype = col
            except ValueError:
                continue
            if bool(df[col].iloc[0]):
                interactions.append({"residue": str(prot_res), "type": str(itype)})
        return {"interactions": interactions, "n_interactions": len(interactions)}

    def parse_artifacts(self, raw: dict, data: ProLIFInput, workdir: Path) -> dict:
        # Summarize counts by interaction type for quick UI badges.
        by_type: dict[str, int] = {}
        for i in raw["interactions"]:
            by_type[i["type"]] = by_type.get(i["type"], 0) + 1
        return {
            "data": {
                "interactions": raw["interactions"],
                "n_interactions": raw["n_interactions"],
                "by_type": by_type,
                "residues": sorted({i["residue"] for i in raw["interactions"]}),
            },
            "artifacts": {},
        }
