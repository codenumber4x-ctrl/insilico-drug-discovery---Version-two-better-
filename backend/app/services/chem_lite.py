"""Lightweight cheminformatics helpers for the API env.

RDKit in ``openforge-api`` is used ONLY for fast standardization + 2D SVG +
cheap descriptors — never heavy QSAR/docking (those live in worker envs).

Every function degrades gracefully if RDKit is not importable, so the API
skeleton runs under a plain Python interpreter during early bring-up. When
RDKit is present (the real runtime), full results are returned.
"""
from __future__ import annotations

from typing import Any

try:  # pragma: no cover - import guard
    from rdkit import Chem
    from rdkit.Chem import QED, Crippen, Descriptors, Draw
    from rdkit.Chem.MolStandardize import rdMolStandardize

    _HAS_RDKIT = True
except Exception:  # noqa: BLE001
    _HAS_RDKIT = False


def rdkit_available() -> bool:
    return _HAS_RDKIT


def standardize(smiles: str) -> dict[str, Any] | None:
    """Return canonical SMILES + InChIKey for a SMILES, or None if invalid.

    Without RDKit, echoes the input SMILES and leaves inchikey None so callers
    can still persist the molecule (descriptors filled in later by a worker).
    """
    if not _HAS_RDKIT:
        return {"smiles": smiles, "inchikey": None, "standardized": False}

    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        return None
    # Normalize: remove salts, reionize, canonical tautomer.
    cleaner = rdMolStandardize.CleanupParameters()
    mol = rdMolStandardize.Cleanup(mol, cleaner)
    parent = rdMolStandardize.FragmentParent(mol)
    uncharged = rdMolStandardize.Uncharger().uncharge(parent)
    canonical = Chem.MolToSmiles(uncharged)
    inchikey = Chem.MolToInchiKey(uncharged)
    return {"smiles": canonical, "inchikey": inchikey, "standardized": True}


def descriptors(smiles: str) -> dict[str, Any]:
    """Cheap, fast physicochemical descriptors + rule flags."""
    if not _HAS_RDKIT:
        return {"_rdkit": False}

    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        return {"_rdkit": True, "valid": False}

    mw = Descriptors.MolWt(mol)
    clogp = Crippen.MolLogP(mol)
    hbd = Descriptors.NumHDonors(mol)
    hba = Descriptors.NumHAcceptors(mol)
    tpsa = Descriptors.TPSA(mol)
    rotb = Descriptors.NumRotatableBonds(mol)
    try:
        qed = QED.qed(mol)
    except Exception:  # noqa: BLE001
        qed = None

    lipinski_violations = sum(
        [mw > 500, clogp > 5, hbd > 5, hba > 10]
    )
    veber_ok = rotb <= 10 and tpsa <= 140

    return {
        "_rdkit": True,
        "valid": True,
        "mw": round(mw, 2),
        "clogp": round(clogp, 2),
        "hbd": hbd,
        "hba": hba,
        "tpsa": round(tpsa, 2),
        "rotatable_bonds": rotb,
        "qed": round(qed, 3) if qed is not None else None,
        "lipinski_violations": lipinski_violations,
        "lipinski_pass": lipinski_violations <= 1,
        "veber_pass": veber_ok,
    }


def to_svg(smiles: str, width: int = 300, height: int = 220) -> str | None:
    """2D depiction as an SVG string (for inline table/card rendering)."""
    if not _HAS_RDKIT:
        return None
    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        return None
    drawer = Draw.rdMolDraw2D.MolDraw2DSVG(width, height)
    drawer.DrawMolecule(mol)
    drawer.FinishDrawing()
    return drawer.GetDrawingText()
