"""Declarative registry of every tool the platform can orchestrate.

Drives the ``/tools`` API, pipeline-node palette, and UI badges
("Phase 2 / Requires GPU"). Keeping this declarative means the frontend and
pipeline engine share one source of truth about what exists, which env/queue it
runs in, and its license.
"""
from __future__ import annotations

from enum import Enum

from pydantic import BaseModel


class Phase(str, Enum):
    phase1 = "phase1"   # CPU-viable on a laptop now
    phase2 = "phase2"   # pluggable extension (GPU / extended worker)


class ToolCategory(str, Enum):
    ingest = "ingest"
    prep = "prep"
    pocket = "pocket"
    cheminformatics = "cheminformatics"
    qsar = "qsar"
    admet = "admet"
    docking = "docking"
    interactions = "interactions"
    retrosynthesis = "retrosynthesis"
    structure_prediction = "structure_prediction"
    generative = "generative"
    free_energy = "free_energy"
    md = "md"


class ToolSpec(BaseModel):
    name: str
    label: str
    category: ToolCategory
    phase: Phase
    env: str                 # micromamba env / celery queue
    license: str
    requires_gpu: bool = False
    enabled: bool = True
    description: str = ""


TOOLS: list[ToolSpec] = [
    # --- Phase 1 (laptop/CPU) ---
    ToolSpec(name="rdkit_standardize", label="RDKit Standardize", category=ToolCategory.cheminformatics,
             phase=Phase.phase1, env="api", license="BSD-3-Clause",
             description="Salt/tautomer standardization, canonical SMILES + InChIKey, descriptors, PAINS/Brenk, 2D SVG."),
    ToolSpec(name="pdbfixer", label="PDBFixer Prep", category=ToolCategory.prep,
             phase=Phase.phase1, env="dock", license="MIT",
             description="Remove solvent, fix missing residues/atoms, protonate at pH 7.4."),
    ToolSpec(name="p2rank", label="P2Rank Pockets", category=ToolCategory.pocket,
             phase=Phase.phase1, env="dock", license="MIT",
             description="ML binding-pocket prediction via Java CLI; returns ranked pockets + boxes."),
    ToolSpec(name="vina", label="AutoDock Vina 1.2", category=ToolCategory.docking,
             phase=Phase.phase1, env="dock", license="Apache-2.0",
             description="Meeko ligand/receptor prep + Vina docking; poses reconstructed to SDF."),
    ToolSpec(name="prolif", label="ProLIF Fingerprints", category=ToolCategory.interactions,
             phase=Phase.phase1, env="dock", license="Apache-2.0",
             description="Residue-level 3D interaction fingerprints (HBD/HBA/hydrophobic/pi/ionic)."),
    ToolSpec(name="admet_ai", label="ADMET-AI", category=ToolCategory.admet,
             phase=Phase.phase1, env="chem", license="MIT",
             description="~40+ TDC ADMET endpoints + DrugBank percentiles."),
    ToolSpec(name="chemprop", label="Chemprop v2 QSAR", category=ToolCategory.qsar,
             phase=Phase.phase1, env="chem", license="MIT",
             description="D-MPNN target-specific activity models for fast library pre-filtering."),
    ToolSpec(name="aizynthfinder", label="AiZynthFinder", category=ToolCategory.retrosynthesis,
             phase=Phase.phase1, env="synth", license="MIT",
             description="MCTS retrosynthesis; is_solved, steps, in-stock precursors, reaction tree."),
    # --- Phase 2 (pluggable extensions) ---
    ToolSpec(name="boltz2", label="Boltz-2 Structure", category=ToolCategory.structure_prediction,
             phase=Phase.phase2, env="dl", license="MIT", requires_gpu=True, enabled=False,
             description="Co-folding / structure prediction (GPU). Connect an extended worker."),
    ToolSpec(name="unidock", label="Uni-Dock (GPU)", category=ToolCategory.docking,
             phase=Phase.phase2, env="dl", license="Apache-2.0", requires_gpu=True, enabled=False,
             description="GPU-accelerated batch docking. Connect an extended worker."),
    ToolSpec(name="reinvent4", label="REINVENT 4", category=ToolCategory.generative,
             phase=Phase.phase2, env="dl", license="Apache-2.0", requires_gpu=True, enabled=False,
             description="Generative de novo / scaffold design (GPU)."),
    ToolSpec(name="openmm_md", label="OpenMM MD", category=ToolCategory.md,
             phase=Phase.phase2, env="md", license="LGPL-3.0-or-later", requires_gpu=True, enabled=False,
             description="Long molecular dynamics refinement (GPU recommended)."),
    ToolSpec(name="openfe_rbfe", label="OpenFE (RBFE)", category=ToolCategory.free_energy,
             phase=Phase.phase2, env="md", license="MIT", requires_gpu=True, enabled=False,
             description="Relative binding free energy calculations."),
]

TOOLS_BY_NAME: dict[str, ToolSpec] = {t.name: t for t in TOOLS}


def get_tool(name: str) -> ToolSpec | None:
    return TOOLS_BY_NAME.get(name)
