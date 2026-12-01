"""Invoke worker adapters in their isolated micromamba env from the API.

Bridges the API process (openforge-api) to a tool that must run in another env
by shelling out to ``micromamba run -n <env> python -m workers.common.runner``.
This is the synchronous path used by services and (later) wrapped by Celery
tasks. Results come back as ToolResult-shaped dicts via a JSON file.
"""
from __future__ import annotations

import json
import os
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from app.config import settings

# repo root = backend/.. ; workers + runner live there.
_REPO_ROOT = Path(__file__).resolve().parents[3]

# adapter name -> (env, "module:ClassName")
ADAPTER_SPECS: dict[str, tuple[str, str]] = {
    "pdbfixer": ("openforge-dock", "workers.dock_adapter:PDBFixerAdapter"),
    "p2rank": ("openforge-dock", "workers.dock_adapter:P2RankAdapter"),
    "vina": ("openforge-dock", "workers.dock_adapter:VinaAdapter"),
    "prolif": ("openforge-dock", "workers.dock_adapter:ProLIFAdapter"),
    "rdkit_standardize": ("openforge-chem", "workers.chem_adapter:RDKitAdapter"),
    "admet_ai": ("openforge-chem", "workers.chem_adapter:AdmetAIAdapter"),
    "chemprop": ("openforge-chem", "workers.chem_adapter:ChempropAdapter"),
    "aizynthfinder": ("openforge-synth", "workers.synth_adapter:AiZynthAdapter"),
    # Phase-2 stubs (pure-python; run in-process, report 'skipped').
    "boltz2": ("openforge-api", "workers.extensions.phase2:Boltz2Adapter"),
    "unidock": ("openforge-api", "workers.extensions.phase2:UniDockAdapter"),
    "reinvent4": ("openforge-api", "workers.extensions.phase2:Reinvent4Adapter"),
    "openmm_md": ("openforge-api", "workers.extensions.phase2:OpenMMMDAdapter"),
    "openfe_rbfe": ("openforge-api", "workers.extensions.phase2:OpenFEAdapter"),
}

# Phase-2 stubs run in-process (no heavy deps) regardless of adapters_in_process.
_IN_PROCESS_TOOLS = {"boltz2", "unidock", "reinvent4", "openmm_md", "openfe_rbfe"}


class AdapterInvocationError(RuntimeError):
    pass


def run_adapter(
    tool: str,
    payload: dict[str, Any],
    workdir: str | Path | None = None,
    timeout: int = 1200,
) -> dict[str, Any]:
    """Run ``tool`` with ``payload`` and return its ToolResult dict."""
    if tool not in ADAPTER_SPECS:
        raise AdapterInvocationError(f"Unknown adapter: {tool}")
    env_name, spec = ADAPTER_SPECS[tool]

    workdir = Path(workdir or tempfile.mkdtemp(prefix=f"of_{tool}_"))
    workdir.mkdir(parents=True, exist_ok=True)
    in_file = workdir / "input.json"
    out_file = workdir / "result.json"
    in_file.write_text(json.dumps(payload))

    if settings.adapters_in_process or tool in _IN_PROCESS_TOOLS:
        return _run_in_process(spec, payload, workdir)

    cmd = [
        settings.micromamba_bin, "run", "-n", env_name,
        "python", "-m", "workers.common.runner",
        spec, str(in_file), str(workdir), str(out_file),
    ]
    env = {
        **os.environ,
        "MAMBA_ROOT_PREFIX": str(Path(settings.mamba_root_prefix).resolve()),
        "OPENFORGE_P2RANK_HOME": str(Path(settings.p2rank_home).resolve()),
        "OPENFORGE_AIZYNTH_DATA": str(Path(settings.aizynth_data).resolve()),
    }
    proc = subprocess.run(
        cmd, cwd=str(_REPO_ROOT), env=env, timeout=timeout,
        capture_output=True, text=True,
    )
    if not out_file.exists():
        raise AdapterInvocationError(
            f"Adapter {tool} produced no result.\nSTDOUT:{proc.stdout}\nSTDERR:{proc.stderr}"
        )
    return json.loads(out_file.read_text())


def _run_in_process(spec: str, payload: dict, workdir: Path) -> dict:
    """In-process fallback (only valid when the current env has the tool)."""
    import importlib
    import sys

    # Ensure `workers` (repo root) is importable.
    if str(_REPO_ROOT) not in sys.path:
        sys.path.insert(0, str(_REPO_ROOT))

    module_name, _, cls_name = spec.partition(":")
    module = importlib.import_module(module_name)
    adapter_cls = getattr(module, cls_name)
    return adapter_cls().run(payload, workdir)
