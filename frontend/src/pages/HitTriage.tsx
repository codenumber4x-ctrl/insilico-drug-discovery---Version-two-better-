import { useQuery } from "@tanstack/react-query";
import { useMemo } from "react";

import { api } from "../api/client";
import { Panel } from "../components/Panel";
import SarCharts from "../components/SarCharts";
import SarTable, { type SarRow } from "../components/SarTable";

// Tab 3 — Hit Triage & SAR Workbench (LiveDesign + DataWarrior style):
// filter sidebar + virtualized table (inline SVGs, MPO bars, gate status) +
// linked Plotly charts + SDF/CSV import/export.
export default function HitTriage() {
  const { data: projects } = useQuery({ queryKey: ["projects"], queryFn: api.listProjects });
  const project = projects?.[0];

  const { data: molecules } = useQuery({
    queryKey: ["molecules", project?.id],
    queryFn: () => api.listMolecules(project!.id),
    enabled: !!project,
  });

  const rows: SarRow[] = useMemo(
    () =>
      (molecules ?? []).map((m) => ({
        ...m,
        svgUrl: project ? api.moleculeSvgUrl(project.id, m.id) : undefined,
        gate: "pending" as const,
      })),
    [molecules, project],
  );

  return (
    <div className="grid grid-cols-12 gap-4">
      <div className="col-span-2 space-y-3">
        <Panel title="Filters">
          {["Docking score", "QED", "SA score", "MW", "cLogP", "ADMET alerts", "ProLIF residue", "Synth solved"].map(
            (f) => (
              <label key={f} className="mb-2 flex items-center gap-2 text-xs text-gray-400">
                <input type="checkbox" className="accent-forge-accent" /> {f}
              </label>
            ),
          )}
          <p className="mt-2 text-[10px] text-gray-600">Linked filtering · Milestone 3</p>
        </Panel>
      </div>

      <div className="col-span-7 space-y-4">
        <Panel
          title={`Candidates${project ? ` · ${project.name}` : ""}`}
          right={
            <div className="flex gap-2 text-xs">
              <button className="rounded border border-forge-border px-2 py-1">Import SDF/CSV</button>
              <button className="rounded border border-forge-border px-2 py-1">Export</button>
            </div>
          }
        >
          <SarTable rows={rows} />
        </Panel>
      </div>

      <div className="col-span-3">
        <Panel title="Linked Charts" className="h-full">
          <div className="h-[60vh]">
            <SarCharts rows={rows} />
          </div>
        </Panel>
      </div>
    </div>
  );
}
