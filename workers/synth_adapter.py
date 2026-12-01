"""Retrosynthesis adapter (AiZynthFinder) — runs in the ``openforge-synth`` env.

Uses the public USPTO expansion policy + stock downloaded via
``make download-aizynth-data`` (``download_public_data``), which writes a
``config.yml`` into the data directory. Returns solved/steps/in-stock precursors
and the reaction tree JSON.
"""
from __future__ import annotations

import os
from pathlib import Path

from pydantic import BaseModel

from workers.common.base import BaseToolAdapter, ToolExecutionError


class AiZynthInput(BaseModel):
    smiles: str
    aizynth_data: str | None = None     # dir containing config.yml (or OPENFORGE_AIZYNTH_DATA)
    config_file: str | None = None      # explicit config.yml path
    time_limit: int = 120               # seconds for the MCTS search
    max_iterations: int = 100


class AiZynthAdapter(BaseToolAdapter[AiZynthInput]):
    name = "aizynthfinder"
    env = "synth"
    input_model = AiZynthInput

    def _config_path(self, data: AiZynthInput) -> str:
        if data.config_file:
            return data.config_file
        base = data.aizynth_data or os.environ.get("OPENFORGE_AIZYNTH_DATA")
        if not base:
            raise ToolExecutionError(
                "AiZynthFinder needs aizynth_data dir or OPENFORGE_AIZYNTH_DATA "
                "(run `make download-aizynth-data`)"
            )
        cfg = Path(base) / "config.yml"
        if not cfg.exists():
            raise ToolExecutionError(f"config.yml not found in {base}")
        return str(cfg)

    def run_in_isolated_env(self, data: AiZynthInput, workdir: Path) -> dict:
        from aizynthfinder.aizynthfinder import AiZynthFinder

        finder = AiZynthFinder(configfile=self._config_path(data))
        # Select the first available expansion policy + stock.
        if finder.expansion_policy.items:
            finder.expansion_policy.select(finder.expansion_policy.items[0])
        if finder.stock.items:
            finder.stock.select(finder.stock.items[0])
        if getattr(finder, "filter_policy", None) and finder.filter_policy.items:
            finder.filter_policy.select(finder.filter_policy.items[0])

        finder.config.search.time_limit = data.time_limit
        finder.config.search.iteration_limit = data.max_iterations

        finder.target_smiles = data.smiles
        finder.tree_search()
        finder.build_routes()

        stats = finder.extract_statistics()
        routes = finder.routes.dicts or []
        return {"stats": stats, "routes": routes}

    def parse_artifacts(self, raw: dict, data: AiZynthInput, workdir: Path) -> dict:
        import json

        stats = raw["stats"]
        routes = raw["routes"]
        tree_path = workdir / "routes.json"
        tree_path.write_text(json.dumps(routes[:5]))  # top routes

        # Collect in-stock leaf precursors from the best route.
        in_stock = []
        if routes:
            in_stock = _leaf_precursors(routes[0])

        return {
            "data": {
                "is_solved": bool(stats.get("is_solved")),
                "number_of_steps": stats.get("number_of_steps"),
                "number_of_routes": len(routes),
                "top_score": stats.get("top_score"),
                "in_stock_precursors": in_stock,
            },
            "artifacts": {"routes_json": str(tree_path)},
        }


def _leaf_precursors(route: dict) -> list[str]:
    """Walk a route tree and collect in-stock leaf molecule SMILES."""
    out: list[str] = []

    def walk(node: dict) -> None:
        if node.get("type") == "mol":
            children = node.get("children") or []
            if not children and node.get("in_stock"):
                out.append(node.get("smiles", ""))
        for child in node.get("children", []) or []:
            walk(child)

    walk(route)
    return [s for s in out if s]
