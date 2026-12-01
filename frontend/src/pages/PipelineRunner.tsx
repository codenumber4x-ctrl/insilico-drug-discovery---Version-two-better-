import { useQuery } from "@tanstack/react-query";

import { api } from "../api/client";
import { Panel } from "../components/Panel";
import PipelineCanvas from "../components/PipelineCanvas";

// Tab 4 — Pipeline Automator & Job Monitor (KNIME + Tamarind style):
// preset templates, React Flow DAG editor, live WebSocket logs,
// Pause/Approve/Resume checkpoint controls.
const PRESETS = [
  {
    name: "Target-to-Hit Virtual Screen",
    steps: ["Target Prep", "Library Filter (RDKit)", "ADMET-AI + Chemprop", "Vina + ProLIF", "⏸ Human Gate", "AiZynthFinder"],
  },
  { name: "Analog Scoring Sprint", steps: ["RDKit Standardize", "ADMET-AI", "Single-ligand Vina"] },
];

export default function PipelineRunner() {
  const { data: tools } = useQuery({ queryKey: ["tools"], queryFn: api.listTools });

  return (
    <div className="grid grid-cols-12 gap-4">
      <div className="col-span-3 space-y-4">
        <Panel title="Preset Templates">
          {PRESETS.map((p) => (
            <div key={p.name} className="mb-3 rounded border border-forge-border p-3">
              <div className="text-sm font-medium text-gray-200">{p.name}</div>
              <ol className="mt-1 list-inside list-decimal text-[11px] text-gray-500">
                {p.steps.map((s) => (
                  <li key={s}>{s}</li>
                ))}
              </ol>
              <button className="mt-2 w-full rounded bg-forge-accent px-2 py-1 text-xs font-medium text-black">
                Load
              </button>
            </div>
          ))}
        </Panel>

        <Panel title="Tool Palette">
          <div className="space-y-1">
            {(tools ?? []).map((t) => (
              <div
                key={t.name}
                className="flex items-center justify-between rounded border border-forge-border px-2 py-1 text-xs"
              >
                <span className="text-gray-300">{t.label}</span>
                <span
                  className={`rounded px-1.5 py-0.5 text-[9px] uppercase ${
                    t.phase === "phase2"
                      ? "bg-forge-warn/20 text-forge-warn"
                      : "bg-forge-good/20 text-forge-good"
                  }`}
                >
                  {t.phase === "phase2" ? (t.requires_gpu ? "GPU" : "P2") : "P1"}
                </span>
              </div>
            ))}
          </div>
        </Panel>
      </div>

      <div className="col-span-6">
        <Panel title="DAG Editor" className="h-full">
          <div className="h-[70vh]">
            <PipelineCanvas />
          </div>
        </Panel>
      </div>

      <div className="col-span-3">
        <Panel
          title="Live Queue & Logs"
          right={
            <div className="flex gap-1 text-[11px]">
              <button className="rounded border border-forge-border px-2 py-0.5">Pause</button>
              <button className="rounded border border-forge-border px-2 py-0.5">Resume</button>
            </div>
          }
          className="h-full"
        >
          <div className="h-[66vh] overflow-auto rounded bg-forge-bg p-3 font-mono text-[11px] text-gray-500">
            Live WebSocket job logs stream here · Milestone 4
          </div>
        </Panel>
      </div>
    </div>
  );
}
