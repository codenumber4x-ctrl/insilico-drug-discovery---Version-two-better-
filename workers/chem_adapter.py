"""Cheminformatics-env adapters: RDKit, ADMET-AI, Chemprop v2.

Runs in the ``openforge-chem`` micromamba env. RDKit here does the *heavy*
cheminformatics (PAINS/Brenk alerts, SA score, ETKDG conformers) beyond the
lightweight standardization the API env does.
"""
from __future__ import annotations

import csv
import os
import subprocess
import sys
from pathlib import Path

from pydantic import BaseModel

from workers.common.base import BaseToolAdapter, ToolExecutionError


# ---------------------------------------------------------------- RDKit
class RDKitInput(BaseModel):
    smiles: str
    gen_conformer: bool = False
    svg: bool = True


def _sa_score(mol):
    """Synthetic accessibility (1=easy .. 10=hard) via RDKit contrib sascorer."""
    try:
        from rdkit.Chem import RDConfig

        sa_dir = os.path.join(RDConfig.RDContribDir, "SA_Score")
        if sa_dir not in sys.path:
            sys.path.append(sa_dir)
        import sascorer  # type: ignore

        return round(sascorer.calculateScore(mol), 3)
    except Exception:  # noqa: BLE001
        return None


class RDKitAdapter(BaseToolAdapter[RDKitInput]):
    name = "rdkit_standardize"
    env = "chem"
    input_model = RDKitInput

    def run_in_isolated_env(self, data: RDKitInput, workdir: Path) -> dict:
        from rdkit import Chem
        from rdkit.Chem import QED, AllChem, Crippen, Descriptors, Draw
        from rdkit.Chem.FilterCatalog import FilterCatalog, FilterCatalogParams
        from rdkit.Chem.MolStandardize import rdMolStandardize

        mol = Chem.MolFromSmiles(data.smiles)
        if mol is None:
            raise ToolExecutionError(f"Invalid SMILES: {data.smiles!r}")
        mol = rdMolStandardize.FragmentParent(mol)
        mol = rdMolStandardize.Uncharger().uncharge(mol)
        canonical = Chem.MolToSmiles(mol)
        inchikey = Chem.MolToInchiKey(mol)

        # PAINS + Brenk structural alerts.
        params = FilterCatalogParams()
        params.AddCatalog(FilterCatalogParams.FilterCatalogs.PAINS)
        params.AddCatalog(FilterCatalogParams.FilterCatalogs.BRENK)
        catalog = FilterCatalog(params)
        alerts = [e.GetDescription() for e in catalog.GetMatches(mol)]

        desc = {
            "mw": round(Descriptors.MolWt(mol), 2),
            "clogp": round(Crippen.MolLogP(mol), 2),
            "hbd": Descriptors.NumHDonors(mol),
            "hba": Descriptors.NumHAcceptors(mol),
            "tpsa": round(Descriptors.TPSA(mol), 2),
            "rotatable_bonds": Descriptors.NumRotatableBonds(mol),
            "aromatic_rings": Descriptors.NumAromaticRings(mol),
            "qed": round(QED.qed(mol), 3),
            "sa_score": _sa_score(mol),
            "fraction_csp3": round(Descriptors.FractionCSP3(mol), 3),
            "pains_brenk_alerts": alerts,
            "n_alerts": len(alerts),
        }
        lip = sum([desc["mw"] > 500, desc["clogp"] > 5, desc["hbd"] > 5, desc["hba"] > 10])
        desc["lipinski_violations"] = lip
        desc["lipinski_pass"] = lip <= 1
        desc["veber_pass"] = desc["rotatable_bonds"] <= 10 and desc["tpsa"] <= 140

        artifacts = {}
        if data.svg:
            drawer = Draw.rdMolDraw2D.MolDraw2DSVG(320, 240)
            drawer.DrawMolecule(mol)
            drawer.FinishDrawing()
            svg_path = workdir / "depiction.svg"
            svg_path.write_text(drawer.GetDrawingText())
            artifacts["svg"] = str(svg_path)

        if data.gen_conformer:
            m3d = Chem.AddHs(mol)
            p = AllChem.ETKDGv3()
            p.randomSeed = 42
            if AllChem.EmbedMolecule(m3d, p) == 0:
                AllChem.MMFFOptimizeMolecule(m3d)
                sdf = workdir / "conformer.sdf"
                w = Chem.SDWriter(str(sdf))
                w.write(m3d)
                w.close()
                artifacts["conformer_sdf"] = str(sdf)

        return {"canonical_smiles": canonical, "inchikey": inchikey,
                "descriptors": desc, "artifacts": artifacts}

    def parse_artifacts(self, raw: dict, data: RDKitInput, workdir: Path) -> dict:
        return {
            "data": {
                "canonical_smiles": raw["canonical_smiles"],
                "inchikey": raw["inchikey"],
                "descriptors": raw["descriptors"],
            },
            "artifacts": raw["artifacts"],
        }


# ---------------------------------------------------------------- ADMET-AI
class AdmetInput(BaseModel):
    smiles: list[str]


class AdmetAIAdapter(BaseToolAdapter[AdmetInput]):
    name = "admet_ai"
    env = "chem"
    input_model = AdmetInput

    def run_in_isolated_env(self, data: AdmetInput, workdir: Path) -> dict:
        from admet_ai import ADMETModel

        model = ADMETModel()
        preds = model.predict(data.smiles)  # DataFrame indexed by input SMILES
        records = {}
        if hasattr(preds, "to_dict"):
            df = preds
            for smi, row in zip(data.smiles, df.to_dict(orient="records")):
                records[smi] = {k: _num(v) for k, v in row.items()}
        return {"predictions": records}

    def parse_artifacts(self, raw: dict, data: AdmetInput, workdir: Path) -> dict:
        return {"data": {"predictions": raw["predictions"]}, "artifacts": {}}


def _num(v):
    try:
        return round(float(v), 4)
    except (TypeError, ValueError):
        return v


# ---------------------------------------------------------------- Chemprop v2
class ChempropInput(BaseModel):
    mode: str = "predict"                 # "train" | "predict"
    # train: rows of {smiles, label}; predict: list of smiles + model_dir
    train_rows: list[dict] | None = None  # [{"smiles":..., "label":0/1 or float}]
    smiles: list[str] | None = None
    model_dir: str | None = None
    task_type: str = "classification"     # or "regression"
    epochs: int = 20


class ChempropAdapter(BaseToolAdapter[ChempropInput]):
    """D-MPNN QSAR via the chemprop v2 CLI (stable across minor versions)."""

    name = "chemprop"
    env = "chem"
    input_model = ChempropInput

    def run_in_isolated_env(self, data: ChempropInput, workdir: Path) -> dict:
        if data.mode == "train":
            return self._train(data, workdir)
        return self._predict(data, workdir)

    def _train(self, data: ChempropInput, workdir: Path) -> dict:
        if not data.train_rows:
            raise ToolExecutionError("train mode requires train_rows")
        data_csv = workdir / "train.csv"
        with open(data_csv, "w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["smiles", "label"])
            for r in data.train_rows:
                w.writerow([r["smiles"], r["label"]])
        model_dir = workdir / "model"
        warmup = max(1, min(2, data.epochs - 1))  # chemprop requires epochs > warmup
        cmd = [
            "chemprop", "train",
            "--data-path", str(data_csv),
            "--task-type", data.task_type,
            "--save-dir", str(model_dir),
            "--epochs", str(data.epochs),
            "--warmup-epochs", str(warmup),
            "--num-workers", "0",
            "--smiles-columns", "smiles",
            "--target-columns", "label",
        ]
        proc = subprocess.run(cmd, cwd=str(workdir), capture_output=True, text=True, timeout=3600)
        if proc.returncode != 0:
            raise ToolExecutionError(f"chemprop train failed:\n{proc.stderr[-1500:]}")
        return {"model_dir": str(model_dir), "n_train": len(data.train_rows)}

    def _predict(self, data: ChempropInput, workdir: Path) -> dict:
        if not data.smiles or not data.model_dir:
            raise ToolExecutionError("predict mode requires smiles + model_dir")
        test_csv = workdir / "test.csv"
        with open(test_csv, "w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["smiles"])
            for s in data.smiles:
                w.writerow([s])
        preds_csv = workdir / "preds.csv"
        ckpt = self._find_checkpoint(Path(data.model_dir))
        cmd = [
            "chemprop", "predict",
            "--test-path", str(test_csv),
            "--model-paths", str(ckpt),
            "--preds-path", str(preds_csv),
            "--smiles-columns", "smiles",
        ]
        proc = subprocess.run(cmd, cwd=str(workdir), capture_output=True, text=True, timeout=1800)
        if proc.returncode != 0:
            raise ToolExecutionError(f"chemprop predict failed:\n{proc.stderr[-1500:]}")
        preds = {}
        with open(preds_csv, newline="") as fh:
            for row in csv.DictReader(fh):
                smi = row.get("smiles")
                val = next((v for k, v in row.items() if k != "smiles"), None)
                preds[smi] = _num(val)
        return {"predictions": preds, "preds_csv": str(preds_csv)}

    def _find_checkpoint(self, model_dir: Path) -> Path:
        for pat in ("**/best.pt", "**/*.ckpt", "**/*.pt"):
            hits = list(model_dir.glob(pat))
            if hits:
                return hits[0]
        raise ToolExecutionError(f"No chemprop checkpoint under {model_dir}")

    def parse_artifacts(self, raw: dict, data: ChempropInput, workdir: Path) -> dict:
        if data.mode == "train":
            return {"data": {"n_train": raw["n_train"]},
                    "artifacts": {"model_dir": raw["model_dir"]}}
        return {"data": {"predictions": raw["predictions"]},
                "artifacts": {"preds_csv": raw.get("preds_csv", "")}}
