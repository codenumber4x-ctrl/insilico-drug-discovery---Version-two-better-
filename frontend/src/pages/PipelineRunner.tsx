import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { api, type PipelineRun } from "../api/client";
import { useDefaultProject } from "../api/useDefaultProject";
import { Panel } from "../components/Panel";

// Tab 4 — Pipeline Automator & Job Monitor: preset templates, run execution,
// live node status, and Human Checkpoint approve/resume.
const PRESETS: { name: string; dag: { nodes: { id: string; tool: string; params?: object }[]; edges: { source: string; target: string }[] } }[] = [
  {
    name: "Target-to-Hit Virtual Screen",
    dag: {
      nodes: [
        { id: "filter", tool: "library_filter", params: { require_lipinski: true, max_alerts: 2 } },
        { id: "admet", tool: "admet", params: { max_herg: 0.7 } },
        { id: "gate1", tool: "gate" },
        { id: "retro", tool: "boltz2" },
      ],
      edges: [
        { source: "filter", target: "admet" },
        { source: "admet", target: "gate1" },
        { source: "gate1", target: "retro" },
      ],
    },
  },
  {
    name: "Quick RDKit + ADMET Triage",
    dag: {
      nodes: [
        { id: "filter", tool: "library_filter", params: { require_lipinski: true } },
        { id: "admet", tool: "admet", params: {} },
      ],
      edges: [{ source: "filter", target: "admet" }],
    },
  },
];

const STATUS_COLOR: Record<string, string> = {
  done: "text-forge-good",
  failed: "text-forge-bad",
  awaiting_gate: "text-forge-warn",
  pending: "text-gray-500",
};

export default function PipelineRunner() {
  const qc = useQueryClient();
  const { data: project } = useDefaultProject();
  const pid = project?.id;
  const [runId, setRunId] = useState<string | null>(null);

  const { data: tools } = useQuery({ queryKey: ["tools"], queryFn: api.listTools });
  const { data: run } = useQuery({
    queryKey: ["run", pid, runId],
    queryFn: () => api.listRuns(pid!).then((rs) => rs.find((r) => r.id === runId)!),
    enabled: !!pid && !!runId,
    refetchInterval: (q) =>
      (q.state.data as PipelineRun | undefined)?.status === "running" ? 1500 : false,
  });

  const createAndStart = useMutation({
    mutationFn: async (preset: (typeof PRESETS)[number]) => {
      const created = await api.createRun(pid!, { name: preset.name, dag: preset.dag });
      setRunId(created.id);
      return api.startRun(pid!, created.id);
    },
    onSuccess: () => qc.invalidateQueries({ queryKey: ["run", pid, runId] }),
  });

  const approveGate = useMutation({
    mutationFn: (nodeId: string) => {
      const cands = (run?.state?.gate_candidates ?? []) as string[];
      return api.gateDecision(pid!, runId!, { node_id: nodeId, approved_molecule_ids: cands });
    },
    onSuccess: () => qc.invalidateQueries({ queryKey: ["run", pid, runId] }),
  });

  const nodeStatus = (run?.state?.node_status ?? {}) as Record<string, string>;
  const pausedNode = run?.state?.paused_node as string | undefined;
  const dagNodes = (run?.dag?.nodes ?? []) as { id: string; tool: string }[];
  const outputs = (run?.state?.node_outputs ?? {}) as Record<string, Record<string, unknown>>;

  return (
    <div className="grid grid-cols-12 gap-4">
      <div className="col-span-3 space-y-4">
        <Panel title="Preset Templates">
          {PRESETS.map((p) => (
            <div key={p.name} className="mb-3 rounded border border-forge-border p-3">
              <div className="text-sm font-medium text-gray-200">{p.name}</div>
              <ol className="mt-1 list-inside list-decimal text-[11px] text-gray-500">
                {p.dag.nodes.map((n) => (
                  <li key={n.id}>{n.tool === "gate" ? "⏸ Human Gate" : n.tool}</li>
                ))}
              </ol>
              <button
                onClick={() => createAndStart.mutate(p)}
                disabled={!pid || createAndStart.isPending}
                className="mt-2 w-full rounded bg-forge-accent px-2 py-1 text-xs font-medium text-black disabled:opacity-50"
              >
                {createAndStart.isPending ? "Running…" : "Run"}
              </button>
            </div>
          ))}
        </Panel>

        <Panel title="Tool Palette">
          <div className="space-y-1">
            {(tools ?? []).map((t) => (
              <div key={t.name} className="flex items-center justify-between rounded border border-forge-border px-2 py-1 text-xs">
                <span className="text-gray-300">{t.label}</span>
                <span className={`rounded px-1.5 py-0.5 text-[9px] uppercase ${
                  t.phase === "phase2" ? "bg-forge-warn/20 text-forge-warn" : "bg-forge-good/20 text-forge-good"}`}>
                  {t.phase === "phase2" ? (t.requires_gpu ? "GPU" : "P2") : "P1"}
                </span>
              </div>
            ))}
          </div>
        </Panel>
      </div>

      <div className="col-span-6">
        <Panel title="Execution" className="h-full">
          {!run ? (
            <div className="flex h-[70vh] items-center justify-center text-sm text-gray-500">
              Run a preset to execute a pipeline. Nodes execute in topological order;
              Human Gate nodes pause for approval.
            </div>
          ) : (
            <div className="space-y-3">
              <div className="flex items-center gap-2 text-sm">
                <span className="text-gray-400">Status:</span>
                <span className={`font-medium ${
                  run.status === "completed" ? "text-forge-good" :
                  run.status === "paused" ? "text-forge-warn" :
                  run.status === "failed" ? "text-forge-bad" : "text-forge-accent"}`}>
                  {run.status}
                </span>
                {run.state?.frontier != null && (
                  <span className="text-xs text-gray-500">
                    · frontier: {(run.state.frontier as string[]).length} molecules
                  </span>
                )}
              </div>

              <div className="space-y-2">
                {dagNodes.map((n, i) => {
                  const st = nodeStatus[n.id] ?? "pending";
                  const out = outputs[n.id];
                  return (
                    <div key={n.id} className="flex items-start gap-3 rounded border border-forge-border p-2.5">
                      <span className="mt-0.5 text-xs text-gray-600">{i + 1}</span>
                      <div className="flex-1">
                        <div className="flex items-center justify-between">
                          <span className="text-sm text-gray-200">
                            {n.tool === "gate" ? "⏸ Human Gate" : n.tool}
                          </span>
                          <span className={`text-xs ${STATUS_COLOR[st] ?? "text-gray-400"}`}>{st}</span>
                        </div>
                        {out && (
                          <div className="mt-1 text-[11px] text-gray-500">
                            {Object.entries(out).map(([k, v]) => `${k}: ${String(v)}`).join(" · ")}
                          </div>
                        )}
                        {pausedNode === n.id && run.status === "paused" && (
                          <button
                            onClick={() => approveGate.mutate(n.id)}
                            disabled={approveGate.isPending}
                            className="mt-2 rounded bg-forge-good px-3 py-1 text-xs font-medium text-black disabled:opacity-50"
                          >
                            {approveGate.isPending ? "Resuming…" : `Approve ${(run.state?.gate_candidates as string[] ?? []).length} & Resume`}
                          </button>
                        )}
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          )}
        </Panel>
      </div>

      <div className="col-span-3">
        <Panel title="Run State" className="h-full">
          <pre className="h-[70vh] overflow-auto rounded bg-forge-bg p-3 text-[10px] text-gray-500">
            {run ? JSON.stringify(run.state, null, 2) : "No active run"}
          </pre>
        </Panel>
      </div>
    </div>
  );
}
