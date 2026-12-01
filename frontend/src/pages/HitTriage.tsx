import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useMemo, useState } from "react";

import { api, type TriageRow } from "../api/client";
import { useDefaultProject } from "../api/useDefaultProject";
import { Modal } from "../components/Modal";
import { Panel } from "../components/Panel";
import SarCharts from "../components/SarCharts";
import SarTable, { type SarTableRow } from "../components/SarTable";

function parseSmilesInput(text: string): string[] {
  // Accept newline list, or CSV with a 'smiles' column (first token per line).
  const lines = text.split(/\r?\n/).map((l) => l.trim()).filter(Boolean);
  if (lines.length === 0) return [];
  const header = lines[0].toLowerCase();
  const isCsv = header.includes("smiles") || header.includes(",");
  const body = header.includes("smiles") ? lines.slice(1) : lines;
  return body
    .map((l) => (isCsv ? l.split(/[,\t]/)[0] : l).trim())
    .filter((s) => s && !s.toLowerCase().startsWith("smiles"));
}

function ImportModal({
  pid,
  onClose,
  onDone,
}: {
  pid: string;
  onClose: () => void;
  onDone: () => void;
}) {
  const [text, setText] = useState("");
  const imp = useMutation({
    mutationFn: (smiles: string[]) => api.createMoleculesBatch(pid, smiles),
    onSuccess: () => {
      onDone();
      onClose();
    },
  });
  const smiles = parseSmilesInput(text);
  return (
    <Modal title="Import molecules" onClose={onClose}>
      <div className="space-y-3 text-sm">
        <p className="text-gray-400">
          Paste SMILES (one per line) or a CSV with a <code>smiles</code> column.
          Invalid entries are skipped; duplicates dedupe by InChIKey.
        </p>
        <textarea
          value={text}
          onChange={(e) => setText(e.target.value)}
          rows={8}
          spellCheck={false}
          placeholder={"CCO\nc1ccccc1\nCC(=O)Oc1ccccc1C(=O)O"}
          className="w-full resize-none rounded border border-forge-border bg-forge-bg px-3 py-2 font-mono text-xs text-gray-200 outline-none focus:border-forge-accent"
        />
        <div className="flex items-center justify-between">
          <span className="text-xs text-gray-500">{smiles.length} molecules detected</span>
          <button
            onClick={() => imp.mutate(smiles)}
            disabled={smiles.length === 0 || imp.isPending}
            className="rounded bg-forge-accent px-3 py-1.5 text-xs font-medium text-black disabled:opacity-50"
          >
            {imp.isPending ? "Importing…" : `Import ${smiles.length}`}
          </button>
        </div>
        {imp.isError && <p className="text-xs text-forge-bad">{(imp.error as Error).message}</p>}
      </div>
    </Modal>
  );
}

interface Filters {
  maxAffinity: number | null;
  minQED: number;
  maxHerg: number;
  synthOnly: boolean;
}

function toCSV(rows: TriageRow[]): string {
  const head = ["name", "smiles", "inchikey", "mw", "clogp", "qed", "sa_score", "affinity_kcal_mol", "hERG", "AMES", "mpo"];
  const lines = rows.map((r) =>
    [r.name ?? "", r.smiles, r.inchikey ?? "", r.mw ?? "", r.clogp ?? "", r.qed ?? "",
     r.sa_score ?? "", r.affinity_kcal_mol ?? "", r.admet?.hERG ?? "", r.admet?.AMES ?? "", r.mpo ?? ""]
      .map((v) => `"${String(v).replace(/"/g, '""')}"`).join(","),
  );
  return [head.join(","), ...lines].join("\n");
}

export default function HitTriage() {
  const qc = useQueryClient();
  const { data: project } = useDefaultProject();
  const pid = project?.id;
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [showImport, setShowImport] = useState(false);
  const [filters, setFilters] = useState<Filters>({
    maxAffinity: null, minQED: 0, maxHerg: 1, synthOnly: false,
  });

  const { data: rows } = useQuery({
    queryKey: ["triage", pid],
    queryFn: () => api.triage(pid!),
    enabled: !!pid,
    refetchInterval: 5000,
  });

  const filtered: SarTableRow[] = useMemo(() => {
    return (rows ?? [])
      .filter((r) => (filters.maxAffinity == null || (r.affinity_kcal_mol ?? 0) <= filters.maxAffinity))
      .filter((r) => (r.qed ?? 1) >= filters.minQED)
      .filter((r) => (r.admet?.hERG ?? 0) <= filters.maxHerg)
      .filter((r) => (!filters.synthOnly || r.synth_solved === true))
      .map((r) => ({
        ...r,
        svgUrl: pid ? api.moleculeSvgUrl(pid, r.id) : undefined,
      }));
  }, [rows, filters, pid]);

  const exportCSV = () => {
    const blob = new Blob([toCSV(filtered)], { type: "text/csv" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "openforge-triage.csv";
    a.click();
    URL.revokeObjectURL(url);
  };

  const selected = filtered.find((r) => r.id === selectedId);

  return (
    <div className="grid grid-cols-12 gap-4">
      <div className="col-span-2 space-y-3">
        <Panel title="Filters">
          <label className="mb-3 block text-xs text-gray-400">
            Max Vina affinity: {filters.maxAffinity ?? "off"}
            <input
              type="range" min={-14} max={-4} step={0.5}
              value={filters.maxAffinity ?? -4}
              onChange={(e) =>
                setFilters((f) => ({ ...f, maxAffinity: Number(e.target.value) === -4 ? null : Number(e.target.value) }))
              }
              className="mt-1 w-full accent-forge-accent"
            />
          </label>
          <label className="mb-3 block text-xs text-gray-400">
            Min QED: {filters.minQED.toFixed(1)}
            <input type="range" min={0} max={1} step={0.1} value={filters.minQED}
              onChange={(e) => setFilters((f) => ({ ...f, minQED: Number(e.target.value) }))}
              className="mt-1 w-full accent-forge-accent" />
          </label>
          <label className="mb-3 block text-xs text-gray-400">
            Max hERG: {filters.maxHerg.toFixed(1)}
            <input type="range" min={0} max={1} step={0.1} value={filters.maxHerg}
              onChange={(e) => setFilters((f) => ({ ...f, maxHerg: Number(e.target.value) }))}
              className="mt-1 w-full accent-forge-accent" />
          </label>
          <label className="flex items-center gap-2 text-xs text-gray-400">
            <input type="checkbox" checked={filters.synthOnly} className="accent-forge-accent"
              onChange={(e) => setFilters((f) => ({ ...f, synthOnly: e.target.checked }))} />
            Synthesizable only
          </label>
          <div className="mt-3 text-[11px] text-gray-500">
            {filtered.length} / {rows?.length ?? 0} molecules
          </div>
        </Panel>
      </div>

      <div className="col-span-7 space-y-4">
        <Panel
          title={`Candidates${project ? ` · ${project.name}` : ""}`}
          right={
            <div className="flex gap-2">
              <button onClick={() => setShowImport(true)} className="rounded border border-forge-border px-2 py-1 text-xs hover:border-forge-accent">
                Import
              </button>
              <button onClick={exportCSV} className="rounded border border-forge-border px-2 py-1 text-xs hover:border-forge-accent">
                Export CSV
              </button>
            </div>
          }
        >
          <SarTable rows={filtered} selectedId={selectedId} onSelect={(r) => setSelectedId(r.id)} />
        </Panel>
      </div>

      <div className="col-span-3 space-y-4">
        <Panel title="Affinity vs QED (MPO)" className="h-[52vh]">
          <div className="h-[44vh]">
            <SarCharts rows={filtered} onSelect={setSelectedId} />
          </div>
        </Panel>
        {selected && (
          <Panel title="Selected">
            <div className="space-y-1 text-xs">
              <div className="font-medium text-gray-100">{selected.name ?? selected.inchikey}</div>
              <div className="break-all text-gray-500">{selected.smiles}</div>
              <div className="mt-2 grid grid-cols-2 gap-1 text-gray-400">
                <span>MPO: <span className="text-forge-accent">{selected.mpo ?? "—"}</span></span>
                <span>Vina: {selected.affinity_kcal_mol ?? "—"}</span>
                <span>QED: {selected.qed ?? "—"}</span>
                <span>SA: {selected.sa_score ?? "—"}</span>
              </div>
              {selected.prolif_residues.length > 0 && (
                <div className="mt-2">
                  <div className="text-gray-500">ProLIF contacts</div>
                  <div className="flex flex-wrap gap-1">
                    {selected.prolif_residues.slice(0, 12).map((r) => (
                      <span key={r} className="rounded bg-forge-border px-1.5 py-0.5 text-[10px] text-gray-300">{r}</span>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </Panel>
        )}
      </div>

      {showImport && pid && (
        <ImportModal
          pid={pid}
          onClose={() => setShowImport(false)}
          onDone={() => qc.invalidateQueries({ queryKey: ["triage", pid] })}
        />
      )}
    </div>
  );
}
