import { useMutation } from "@tanstack/react-query";
import { Suspense, lazy, useState } from "react";

import { api } from "../api/client";
import { useDefaultProject } from "../api/useDefaultProject";
import { Panel } from "../components/Panel";

// Ketcher + its Indigo WASM is large (~17 MB), so load it only when this tab
// opens, keeping the initial app bundle small.
const KetcherEditor = lazy(() => import("../components/KetcherEditor"));

// Tab 2 — Design Workspace: sketch/edit a molecule, "Evaluate Analog" runs
// RDKit + ADMET-AI, results shown as traffic-light cards.
const EXAMPLES = [
  { name: "Imatinib", smiles: "Cc1ccc(NC(=O)c2ccc(CN3CCN(C)CC3)cc2)cc1Nc1nccc(-c2cccnc2)n1" },
  { name: "Dasatinib", smiles: "Cc1nc(Nc2ncc(C(=O)Nc3c(C)cccc3Cl)s2)cc(N2CCN(CCO)CC2)n1" },
  { name: "Gefitinib", smiles: "COc1cc2ncnc(Nc3ccc(F)c(Cl)c3)c2cc1OCCCN1CCOCC1" },
  { name: "Aspirin", smiles: "CC(=O)Oc1ccccc1C(=O)O" },
];

const ADMET_PANEL = [
  { key: "hERG", label: "hERG", flip: false },
  { key: "AMES", label: "AMES mutagenicity", flip: false },
  { key: "DILI", label: "DILI (liver)", flip: false },
  { key: "BBB_Martins", label: "BBB penetration", flip: true },
  { key: "CYP3A4_Veith", label: "CYP3A4 inhibition", flip: false },
  { key: "Bioavailability_Ma", label: "Oral bioavailability", flip: true },
];

function Light({ v, flip }: { v: number | undefined; flip: boolean }) {
  if (v == null) return <span className="text-gray-600">—</span>;
  const risk = flip ? 1 - v : v;
  const c = risk < 0.33 ? "#22c55e" : risk < 0.66 ? "#f59e0b" : "#ef4444";
  return (
    <span className="inline-flex items-center gap-2">
      <span className="h-3 w-3 rounded-full" style={{ background: c }} />
      <span className="text-xs text-gray-300">{v.toFixed(3)}</span>
    </span>
  );
}

export default function DesignWorkspace() {
  const { data: project } = useDefaultProject();
  const pid = project?.id;
  const [smiles, setSmiles] = useState("Cc1ccc(NC(=O)c2ccc(CN3CCN(C)CC3)cc2)cc1Nc1nccc(-c2cccnc2)n1");
  const [previewSvg, setPreviewSvg] = useState<string | null>(null);
  const [result, setResult] = useState<Record<string, unknown> | null>(null);
  const [admet, setAdmet] = useState<Record<string, number> | null>(null);

  const evaluate = useMutation({
    mutationFn: async (smi: string) => {
      // create (dedups) then analyze
      const mol = await api.createMolecule(pid!, { smiles: smi });
      const svgUrl = api.moleculeSvgUrl(pid!, mol.id);
      try {
        const svg = await (await fetch(svgUrl)).text();
        setPreviewSvg(svg);
      } catch {
        /* ignore */
      }
      const summary = await api.analyzeMolecule(pid!, mol.id);
      // fetch full admet from scores
      const scores = await api.moleculeScores(pid!, mol.id);
      const all = scores.find((s) => s.tool === "admet_ai" && s.key === "all");
      return { summary, admet: (all?.value_json ?? {}) as Record<string, number>, mol };
    },
    onSuccess: (data) => {
      setResult(data.summary);
      setAdmet(data.admet);
    },
  });

  const rdkit = (result?.rdkit ?? {}) as { qed?: number; sa_score?: number; n_alerts?: number };

  return (
    <div className="grid grid-cols-12 gap-4">
      <div className="col-span-4">
        <Panel
          title="2D Sketch"
          right={
            <button
              onClick={() => evaluate.mutate(smiles)}
              disabled={!pid || evaluate.isPending}
              className="rounded bg-forge-accent px-2.5 py-1 text-xs font-medium text-black disabled:opacity-50"
            >
              {evaluate.isPending ? "Evaluating…" : "Evaluate Analog"}
            </button>
          }
          className="h-full"
        >
          <div className="mb-2 flex flex-wrap gap-1">
            {EXAMPLES.map((e) => (
              <button
                key={e.name}
                onClick={() => {
                  setSmiles(e.smiles);
                  setPreviewSvg(null);
                }}
                className="rounded border border-forge-border px-2 py-0.5 text-[11px] text-gray-400 hover:border-forge-accent hover:text-gray-200"
              >
                {e.name}
              </button>
            ))}
          </div>
          <div className="h-[64vh]">
            <Suspense
              fallback={
                <div className="flex h-full items-center justify-center text-sm text-gray-500">
                  Loading sketcher…
                </div>
              }
            >
              <KetcherEditor smiles={smiles} previewSvg={previewSvg} onChange={setSmiles} />
            </Suspense>
          </div>
        </Panel>
      </div>

      <div className="col-span-4">
        <Panel title="Properties (RDKit)" className="h-full">
          {result ? (
            <div className="grid grid-cols-3 gap-3 text-center">
              {[
                { l: "QED", v: rdkit.qed?.toFixed(3) },
                { l: "SA score", v: rdkit.sa_score?.toFixed(2) },
                { l: "Alerts", v: rdkit.n_alerts },
              ].map((x) => (
                <div key={x.l} className="rounded-md border border-forge-border p-3">
                  <div className="text-lg font-semibold text-gray-100">{x.v ?? "—"}</div>
                  <div className="text-[11px] text-gray-500">{x.l}</div>
                </div>
              ))}
            </div>
          ) : (
            <div className="text-sm text-gray-500">Evaluate an analog to see RDKit properties.</div>
          )}
          {evaluate.isError && (
            <p className="mt-3 text-xs text-forge-bad">{(evaluate.error as Error).message}</p>
          )}
        </Panel>
      </div>

      <div className="col-span-4">
        <Panel title="ADMET-AI Inspector" className="h-full">
          {admet ? (
            <div className="space-y-2">
              {ADMET_PANEL.map((e) => (
                <div key={e.key} className="flex items-center justify-between border-b border-forge-border/50 pb-1.5">
                  <span className="text-xs text-gray-400">{e.label}</span>
                  <Light v={admet[e.key]} flip={e.flip} />
                </div>
              ))}
              <p className="pt-2 text-[10px] text-gray-600">
                Green = favorable · Red = liability. Full 100+ endpoint set stored per molecule.
              </p>
            </div>
          ) : (
            <div className="text-sm text-gray-500">Evaluate an analog to see ADMET-AI predictions.</div>
          )}
        </Panel>
      </div>
    </div>
  );
}
