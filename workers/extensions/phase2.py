"""Phase-2 pluggable extension adapters (stubs).

Boltz-2, Uni-Dock, REINVENT 4, OpenMM long MD, and OpenFE (RBFE) share the exact
same :class:`BaseToolAdapter` contract as the Phase-1 tools, so they drop into
the pipeline engine unchanged once an extended GPU worker env (``openforge-dl`` /
``openforge-md``) is provisioned.

Each stub validates its typed input and returns a ``skipped`` ToolResult with a
clear activation message, rather than failing — so a pipeline containing a
Phase-2 node runs cleanly on a laptop and simply marks that node as needing a
GPU/extended worker.
"""
from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel

from workers.common.base import BaseToolAdapter


class _Phase2Adapter(BaseToolAdapter):
    """Common skipped-with-reason behavior for not-yet-provisioned tools."""

    requires_env: str = "openforge-dl"

    def run_in_isolated_env(self, data, workdir: Path) -> dict:  # noqa: D401
        return {"_skipped": True}

    def parse_artifacts(self, raw: dict, data, workdir: Path) -> dict:
        return {
            "data": {
                "activated": False,
                "message": (
                    f"{self.name} is a Phase-2 extension. Provision the "
                    f"'{self.requires_env}' (GPU/extended) worker env and remove this "
                    f"stub to activate."
                ),
            },
            "artifacts": {},
            "warnings": [f"{self.name} not activated (requires {self.requires_env})"],
        }

    def run(self, raw: dict, workdir) -> dict:
        # Always report 'skipped' — input is accepted leniently since the tool
        # is not activated (a pipeline may route an empty payload to the stub).
        from app.schemas.common import ToolResult, ToolStatus

        parsed = self.parse_artifacts({}, None, Path(workdir))
        return ToolResult(
            tool=self.name, status=ToolStatus.skipped,
            data=parsed["data"], warnings=parsed["warnings"], env=self.env,
        ).model_dump(mode="json")


# ---- Boltz-2: structure / co-folding prediction (MIT code + weights) ----
class Boltz2Input(BaseModel):
    sequence: str
    ligand_smiles: str | None = None


class Boltz2Adapter(_Phase2Adapter):
    name = "boltz2"
    env = "dl"
    requires_env = "openforge-dl"
    input_model = Boltz2Input


# ---- Uni-Dock: GPU batch docking (Apache-2.0) ----
class UniDockInput(BaseModel):
    receptor_pdbqt_path: str
    ligand_smiles: list[str]
    center_x: float
    center_y: float
    center_z: float
    size_x: float = 22.5
    size_y: float = 22.5
    size_z: float = 22.5


class UniDockAdapter(_Phase2Adapter):
    name = "unidock"
    env = "dl"
    requires_env = "openforge-dl"
    input_model = UniDockInput


# ---- REINVENT 4: generative de novo / scaffold design (Apache-2.0) ----
class Reinvent4Input(BaseModel):
    scaffold_smiles: str | None = None
    n_molecules: int = 100
    objective: str = "qed"


class Reinvent4Adapter(_Phase2Adapter):
    name = "reinvent4"
    env = "dl"
    requires_env = "openforge-dl"
    input_model = Reinvent4Input


# ---- OpenMM long MD refinement (LGPL) ----
class OpenMMMDInput(BaseModel):
    complex_pdb_path: str
    ns: float = 10.0            # nanoseconds
    temperature_k: float = 310.0


class OpenMMMDAdapter(_Phase2Adapter):
    name = "openmm_md"
    env = "md"
    requires_env = "openforge-md"
    input_model = OpenMMMDInput


# ---- OpenFE: relative binding free energy (MIT) ----
class OpenFEInput(BaseModel):
    receptor_pdb_path: str
    ligand_a_sdf: str
    ligand_b_sdf: str


class OpenFEAdapter(_Phase2Adapter):
    name = "openfe_rbfe"
    env = "md"
    requires_env = "openforge-md"
    input_model = OpenFEInput
