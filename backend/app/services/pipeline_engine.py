"""Pipeline engine — topological DAG runner with Human Checkpoint pause/resume.

A PipelineRun holds a DAG (``{"nodes": [...], "edges": [...]}``) compatible with
React Flow. Each node has an ``id`` and a ``tool`` (plus ``params``). The engine
carries a *frontier* of molecule ids through the graph; tool nodes score/filter
that set, and ``gate`` nodes pause the run for human approval. State is persisted
on the run so execution resumes exactly where it paused (survives restarts).

Node tools supported in Phase 1:
    library_filter   RDKit rule/alert filtering
    admet            ADMET-AI scoring (+ optional endpoint cutoffs)
    dock             Meeko+Vina docking into a pocket (+ affinity cutoff) + ProLIF
    retrosynthesis   AiZynthFinder route search (annotate solved)
    gate             Human Checkpoint (pause)
    <phase2 tools>   run as skipped stubs, pass frontier through
"""
from __future__ import annotations

from collections import defaultdict, deque
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import (
    GateStatus,
    Molecule,
    MoleculeScore,
    Pocket,
    PipelineRun,
    RunStatus,
    Structure,
)
from app.services.scoring import DockingService, MoleculeScoringService
from app.services.tool_invoker import run_adapter


class PipelineError(RuntimeError):
    pass


def topological_order(nodes: list[dict], edges: list[dict]) -> list[str]:
    ids = [n["id"] for n in nodes]
    indeg = {i: 0 for i in ids}
    adj: dict[str, list[str]] = defaultdict(list)
    for e in edges:
        src, dst = e.get("source"), e.get("target")
        if src in indeg and dst in indeg:
            adj[src].append(dst)
            indeg[dst] += 1
    q = deque([i for i in ids if indeg[i] == 0])
    order: list[str] = []
    while q:
        n = q.popleft()
        order.append(n)
        for m in adj[n]:
            indeg[m] -= 1
            if indeg[m] == 0:
                q.append(m)
    if len(order) != len(ids):
        raise PipelineError("Pipeline DAG has a cycle")
    return order


class PipelineEngine:
    def __init__(self, db: Session) -> None:
        self.db = db

    # ---------------------------------------------------------- public
    def start(self, run: PipelineRun) -> PipelineRun:
        nodes = run.dag.get("nodes", [])
        edges = run.dag.get("edges", [])
        order = topological_order(nodes, edges)

        # Seed frontier: explicit param or all project molecules.
        frontier = run.params.get("molecule_ids")
        if not frontier:
            frontier = [
                m.id for m in self.db.scalars(
                    select(Molecule).where(Molecule.project_id == run.project_id)
                )
            ]
        run.state = {
            "order": order,
            "cursor": 0,
            "frontier": frontier,
            "node_status": {n: "pending" for n in order},
            "node_outputs": {},
            "gates": run.state.get("gates", {}) if run.state else {},
        }
        run.status = RunStatus.running
        self.db.commit()
        return self._run_loop(run)

    def resume(self, run: PipelineRun) -> PipelineRun:
        """Resume after a gate decision was recorded on run.state['gates']."""
        if run.status != RunStatus.running and run.status != RunStatus.paused:
            return run
        run.status = RunStatus.running
        self.db.commit()
        return self._run_loop(run)

    # ---------------------------------------------------------- internals
    def _nodes_by_id(self, run: PipelineRun) -> dict[str, dict]:
        return {n["id"]: n for n in run.dag.get("nodes", [])}

    def _run_loop(self, run: PipelineRun) -> PipelineRun:
        state = dict(run.state)
        order: list[str] = state["order"]
        nodes = self._nodes_by_id(run)

        while state["cursor"] < len(order):
            node_id = order[state["cursor"]]
            node = nodes[node_id]
            tool = node.get("tool", "")

            if tool == "gate":
                decision = state.get("gates", {}).get(node_id)
                if not decision or decision.get("status") != GateStatus.approved.value:
                    # Pause for human approval.
                    state["node_status"][node_id] = "awaiting_gate"
                    state["paused_node"] = node_id
                    state["gate_candidates"] = list(state["frontier"])
                    run.state = state
                    run.status = RunStatus.paused
                    self.db.commit()
                    return run
                # Approved: narrow frontier to approved molecules.
                approved = decision.get("approved") or state["frontier"]
                state["frontier"] = [m for m in state["frontier"] if m in approved]
                state["node_status"][node_id] = "done"
                state.pop("paused_node", None)
            else:
                try:
                    out = self._run_node(run, node, state["frontier"])
                    state["node_outputs"][node_id] = out.get("summary", {})
                    if "frontier" in out:
                        state["frontier"] = out["frontier"]
                    state["node_status"][node_id] = "done"
                except Exception as exc:  # noqa: BLE001
                    state["node_status"][node_id] = "failed"
                    state["error"] = f"{node_id}: {exc}"
                    run.state = state
                    run.status = RunStatus.failed
                    self.db.commit()
                    return run

            state["cursor"] += 1
            run.state = dict(state)
            self.db.commit()

        run.state = state
        run.status = RunStatus.completed
        self.db.commit()
        return run

    def _mols(self, ids: list[str]) -> list[Molecule]:
        if not ids:
            return []
        return list(self.db.scalars(select(Molecule).where(Molecule.id.in_(ids))))

    def _run_node(self, run: PipelineRun, node: dict, frontier: list[str]) -> dict[str, Any]:
        tool = node["tool"]
        params = node.get("params", {})
        mols = self._mols(frontier)

        if tool == "library_filter":
            return self._step_library_filter(mols, params)
        if tool == "admet":
            return self._step_admet(mols, params)
        if tool == "dock":
            return self._step_dock(run, mols, params)
        if tool == "retrosynthesis":
            return self._step_retro(mols, params)
        # Phase-2 or unknown -> run stub (reports 'skipped'), pass frontier through.
        if tool in {"boltz2", "unidock", "reinvent4", "openmm_md", "openfe_rbfe"}:
            res = run_adapter(tool, {}, timeout=60)
            return {"frontier": frontier,
                    "summary": {"tool": tool, "status": res.get("status"),
                                "message": res.get("data", {}).get("message")}}
        return {"frontier": frontier, "summary": {"tool": tool, "passthrough": True}}

    # ---- step implementations ----
    def _step_library_filter(self, mols: list[Molecule], params: dict) -> dict:
        max_alerts = params.get("max_alerts", 999)
        require_lipinski = params.get("require_lipinski", False)
        require_veber = params.get("require_veber", False)
        kept = []
        scorer = MoleculeScoringService(self.db)
        for m in mols:
            d = m.descriptors or {}
            if not d.get("_rdkit") and "qed" not in d:
                scorer.score(m, run_rdkit=True, run_admet=False)
                d = m.descriptors or {}
            alerts = d.get("n_alerts", 0)
            if alerts > max_alerts:
                continue
            if require_lipinski and not d.get("lipinski_pass", True):
                continue
            if require_veber and not d.get("veber_pass", True):
                continue
            kept.append(m.id)
        return {"frontier": kept, "summary": {"in": len(mols), "kept": len(kept)}}

    def _step_admet(self, mols: list[Molecule], params: dict) -> dict:
        scorer = MoleculeScoringService(self.db)
        max_herg = params.get("max_herg")
        kept = []
        for m in mols:
            scorer.score(m, run_rdkit=False, run_admet=True)
            if max_herg is not None:
                row = self.db.query(MoleculeScore).filter_by(
                    molecule_id=m.id, tool="admet_ai", key="hERG"
                ).first()
                if row and row.value_num is not None and row.value_num > max_herg:
                    continue
            kept.append(m.id)
        return {"frontier": kept, "summary": {"scored": len(mols), "kept": len(kept)}}

    def _step_dock(self, run: PipelineRun, mols: list[Molecule], params: dict) -> dict:
        structure = self.db.get(Structure, params["structure_id"])
        pocket = self.db.get(Pocket, params["pocket_id"])
        if not structure or not pocket:
            raise PipelineError("dock step requires valid structure_id + pocket_id")
        cutoff = params.get("max_affinity")  # keep affinity <= cutoff (more negative is better)
        docker = DockingService(self.db)
        kept = []
        scored = 0
        for m in mols:
            res = docker.dock(m, structure, pocket,
                              exhaustiveness=params.get("exhaustiveness", 8),
                              run_prolif=params.get("run_prolif", True))
            scored += 1
            if cutoff is None or (res["best_affinity"] is not None and res["best_affinity"] <= cutoff):
                kept.append(m.id)
        return {"frontier": kept, "summary": {"docked": scored, "kept": len(kept)}}

    def _step_retro(self, mols: list[Molecule], params: dict) -> dict:
        solved = 0
        results = {}
        for m in mols:
            res = run_adapter("aizynthfinder", {"smiles": m.smiles,
                                                "aizynth_data": params.get("aizynth_data")})
            if res.get("status") == "ok":
                is_solved = res["data"].get("is_solved", False)
                results[m.id] = is_solved
                solved += int(bool(is_solved))
        # Retrosynthesis annotates but does not filter by default.
        return {"frontier": [m.id for m in mols],
                "summary": {"solved": solved, "total": len(mols)}}
