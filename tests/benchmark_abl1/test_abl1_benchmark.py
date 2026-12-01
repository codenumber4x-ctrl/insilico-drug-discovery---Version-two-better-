"""Single-laptop end-to-end benchmark: ABL1 / 1IEP / Imatinib.

Exercises the whole Phase-1 pipeline and asserts the scientifically-correct
outcome:

    1. Fetch ABL1 (P00519) structure 1IEP from RCSB.
    2. Clean with PDBFixer.
    3. Find the ATP pocket with P2Rank.
    4. Redock Imatinib with Meeko + AutoDock Vina 1.2.
         -> assert top-pose heavy-atom RMSD vs crystal STI < 2.0 Å
    5. Verify the Met318 hinge H-bond via ProLIF.
    6. Score Imatinib with ADMET-AI.

Gated behind OPENFORGE_RUN_BENCHMARK=1 (needs the dock + chem micromamba envs);
run via ``make benchmark-abl1``. Adapters are invoked through the normal
tool_invoker (API -> micromamba run -n <env>), so this also validates the
cross-env orchestration path.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[2] / "backend"
sys.path.insert(0, str(BACKEND))

IMATINIB_SMILES = "Cc1ccc(NC(=O)c2ccc(CN3CCN(C)CC3)cc2)cc1Nc1nccc(-c2cccnc2)n1"

pytestmark = pytest.mark.skipif(
    os.getenv("OPENFORGE_RUN_BENCHMARK") != "1",
    reason="benchmark disabled (set OPENFORGE_RUN_BENCHMARK=1; needs dock+chem envs)",
)


@pytest.fixture(scope="module")
def workdir(tmp_path_factory):
    return tmp_path_factory.mktemp("abl1_benchmark")


def _extract_crystal_imatinib(pdb_bytes: bytes, out_pdb: Path) -> Path:
    lines = [
        l for l in pdb_bytes.decode().splitlines()
        if l.startswith("HETATM") and l[17:20].strip() == "STI" and l[21] == "A"
    ]
    out_pdb.write_text("\n".join(lines) + "\n")
    return out_pdb


def test_abl1_imatinib_redock(workdir):
    from rdkit import Chem
    from rdkit.Chem import AllChem

    from app.connectors import rcsb_pdb
    from app.services.tool_invoker import run_adapter

    # 1) Fetch + verify the structure carries Imatinib (STI).
    entry = rcsb_pdb.fetch_entry("1IEP")
    assert "STI" in entry.ligands, "1IEP should contain Imatinib (STI)"
    raw = rcsb_pdb.download_structure("1IEP")
    raw_pdb = workdir / "1IEP.pdb"
    raw_pdb.write_bytes(raw)

    # 2) PDBFixer prep.
    fix = run_adapter(
        "pdbfixer",
        {"pdb_path": str(raw_pdb), "remove_heterogens": True, "ph": 7.4},
        workdir=workdir / "fix",
    )
    assert fix["status"] == "ok", fix.get("error")
    prepared = fix["artifacts"]["prepared_pdb"]

    # 3) P2Rank pockets -> top pocket center.
    pk = run_adapter("p2rank", {"pdb_path": prepared}, workdir=workdir / "pockets")
    assert pk["status"] == "ok", pk.get("error")
    pockets = pk["data"]["pockets"]
    assert pockets, "P2Rank found no pockets"
    top = pockets[0]

    # 4) Redock Imatinib into the top pocket.
    dock = run_adapter(
        "vina",
        {
            "receptor_pdb_path": prepared,
            "ligand_smiles": IMATINIB_SMILES,
            "center_x": top["center_x"], "center_y": top["center_y"], "center_z": top["center_z"],
            "exhaustiveness": 8, "n_poses": 9, "seed": 42,
        },
        workdir=workdir / "vina",
    )
    assert dock["status"] == "ok", dock.get("error")
    assert dock["data"]["best_affinity"] < -8.0, "Imatinib should bind ABL1 strongly"
    poses_sdf = dock["artifacts"]["poses_sdf"]

    # RMSD of top pose vs crystal Imatinib.
    crystal_pdb = _extract_crystal_imatinib(raw, workdir / "sti.pdb")
    cryst = Chem.MolFromPDBFile(str(crystal_pdb), removeHs=True, sanitize=False)
    cryst = AllChem.AssignBondOrdersFromTemplate(Chem.MolFromSmiles(IMATINIB_SMILES), cryst)
    cryst = Chem.RemoveHs(cryst)
    top_pose = next(m for m in Chem.SDMolSupplier(poses_sdf, removeHs=True) if m)
    top_pose = Chem.RemoveHs(top_pose)
    rmsd = AllChem.GetBestRMS(Chem.Mol(top_pose), Chem.Mol(cryst))
    assert rmsd < 2.0, f"Redock RMSD {rmsd:.2f} Å exceeds 2.0 Å"

    # 5) ProLIF -> Met318 hinge H-bond.
    prolif = run_adapter(
        "prolif",
        {"receptor_pdb_path": prepared, "poses_sdf_path": poses_sdf, "pose_index": 0},
        workdir=workdir / "prolif",
    )
    assert prolif["status"] == "ok", prolif.get("error")
    residues = prolif["data"]["residues"]
    assert any("MET318" in r.upper() for r in residues), (
        f"Expected Met318 hinge interaction; got {residues}"
    )

    # 6) ADMET-AI score.
    admet = run_adapter("admet_ai", {"smiles": [IMATINIB_SMILES]}, workdir=workdir / "admet")
    assert admet["status"] == "ok", admet.get("error")
    preds = admet["data"]["predictions"][IMATINIB_SMILES]
    assert len(preds) > 40, "ADMET-AI should return 40+ endpoints"

    print(
        f"\nABL1 BENCHMARK PASSED: affinity={dock['data']['best_affinity']:.2f} kcal/mol, "
        f"RMSD={rmsd:.2f} Å, Met318 hinge H-bond present, {len(preds)} ADMET endpoints."
    )
