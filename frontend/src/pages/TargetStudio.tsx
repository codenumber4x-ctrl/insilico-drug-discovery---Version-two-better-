import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useMemo, useState } from "react";

import { api, type Structure } from "../api/client";
import { useDefaultProject } from "../api/useDefaultProject";
import MolstarViewport from "../components/MolstarViewport";
import { Panel } from "../components/Panel";
import { useSettings } from "../lib/settings";

const EXAMPLE_TARGETS = [
  { label: "ABL1 (kinase)", q: "ABL1" },
  { label: "EGFR (kinase)", q: "EGFR" },
  { label: "ADRB2 (GPCR)", q: "ADRB2" },
  { label: "1IEP (PDB)", q: "1IEP" },
];

// Tab 1 — Target Studio: search/resolve a target, pick a structure, one-click
// PDBFixer prep + P2Rank pockets, and view it all in Mol*.
export default function TargetStudio() {
  const qc = useQueryClient();
  const { data: project } = useDefaultProject();
  const settings = useSettings();
  const pid = project?.id;

  const [query, setQuery] = useState(settings.defaultTarget || "ABL1");
  const [targetId, setTargetId] = useState<string | null>(null);
  const [structureId, setStructureId] = useState<string | null>(null);
  const [pocketCenter, setPocketCenter] = useState<[number, number, number] | null>(null);
  const [quickPdb, setQuickPdb] = useState("");
  const [viewPdb, setViewPdb] = useState<string | null>(null);

  const { data: targets } = useQuery({
    queryKey: ["targets", pid],
    queryFn: () => api.listTargets(pid!),
    enabled: !!pid,
  });

  const resolveMut = useMutation({
    mutationFn: (q: string) => {
      const body = /^[OPQ][0-9].*/i.test(q)
        ? { uniprot_id: q }
        : /^[0-9][a-z0-9]{3}$/i.test(q)
          ? { pdb_id: q }
          : { gene_symbol: q };
      return api.createTarget(pid!, body, true);
    },
    onSuccess: (t) => {
      setTargetId(t.id);
      qc.invalidateQueries({ queryKey: ["targets", pid] });
    },
  });

  const target = useMemo(
    () => targets?.find((t) => t.id === targetId) ?? targets?.[0],
    [targets, targetId],
  );
  const effectiveTargetId = target?.id ?? null;

  const { data: structures } = useQuery({
    queryKey: ["structures", pid, effectiveTargetId],
    queryFn: () => api.listStructures(pid!, effectiveTargetId!),
    enabled: !!pid && !!effectiveTargetId,
  });

  const { data: pockets } = useQuery({
    queryKey: ["pockets", pid, effectiveTargetId, structureId],
    queryFn: () => api.listPockets(pid!, effectiveTargetId!, structureId!),
    enabled: !!pid && !!effectiveTargetId && !!structureId,
  });

  const prepMut = useMutation({
    mutationFn: (sid: string) => api.prepareStructure(pid!, effectiveTargetId!, sid),
    onSuccess: () =>
      qc.invalidateQueries({ queryKey: ["pockets", pid, effectiveTargetId, structureId] }),
  });

  const ot = (target?.annotations?.opentargets ?? {}) as {
    diseases?: { disease_name: string; score: number }[];
  };
  const structureUrl =
    pid && effectiveTargetId && structureId
      ? api.coordinatesUrl(pid, effectiveTargetId, structureId)
      : undefined;
  // Selecting a backend structure clears any standalone PDB view.
  const effectivePdbId = structureUrl ? undefined : viewPdb ?? undefined;

  return (
    <div className="grid grid-cols-12 gap-4">
      <div className="col-span-4 space-y-4">
        <Panel title="Target Search">
          <div className="flex gap-2">
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && resolveMut.mutate(query)}
              placeholder="Gene (ABL1), UniProt (P00519), or PDB (1IEP)"
              className="flex-1 rounded border border-forge-border bg-forge-bg px-3 py-2 text-sm outline-none focus:border-forge-accent"
            />
            <button
              onClick={() => resolveMut.mutate(query)}
              disabled={!pid || resolveMut.isPending}
              className="rounded bg-forge-accent px-3 py-2 text-sm font-medium text-black hover:opacity-90 disabled:opacity-50"
            >
              {resolveMut.isPending ? "Resolving…" : "Resolve"}
            </button>
          </div>
          <div className="mt-2 flex flex-wrap gap-1">
            {EXAMPLE_TARGETS.map((e) => (
              <button
                key={e.q}
                onClick={() => {
                  setQuery(e.q);
                  resolveMut.mutate(e.q);
                }}
                className="rounded border border-forge-border px-2 py-0.5 text-[11px] text-gray-400 hover:border-forge-accent hover:text-gray-200"
              >
                {e.label}
              </button>
            ))}
          </div>
          {resolveMut.isError && (
            <p className="mt-2 text-xs text-forge-bad">
              {(resolveMut.error as Error).message}
            </p>
          )}

          <div className="mt-3 border-t border-forge-border pt-3">
            <div className="mb-1 text-[11px] text-gray-500">
              Quick view — load any PDB id in 3D (no backend needed)
            </div>
            <div className="flex gap-2">
              <input
                value={quickPdb}
                onChange={(e) => setQuickPdb(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && quickPdb && setViewPdb(quickPdb.toLowerCase())}
                placeholder="e.g. 1IEP"
                className="flex-1 rounded border border-forge-border bg-forge-bg px-3 py-1.5 text-sm outline-none focus:border-forge-accent"
              />
              <button
                onClick={() => quickPdb && setViewPdb(quickPdb.toLowerCase())}
                className="rounded border border-forge-border px-3 py-1.5 text-sm hover:border-forge-accent"
              >
                View
              </button>
            </div>
          </div>
          {target && (
            <div className="mt-3 space-y-1 text-xs">
              <div className="text-sm font-medium text-gray-100">
                {target.gene_symbol} · {target.uniprot_id}
              </div>
              <div className="text-gray-400">{target.organism}</div>
              <div className="flex flex-wrap gap-1 pt-1">
                {(target.annotations?.is_kinase as boolean) && (
                  <span className="rounded bg-forge-accent/20 px-2 py-0.5 text-forge-accent">kinase</span>
                )}
                {(target.annotations?.is_gpcr as boolean) && (
                  <span className="rounded bg-forge-accent/20 px-2 py-0.5 text-forge-accent">GPCR</span>
                )}
              </div>
              {ot.diseases && ot.diseases.length > 0 && (
                <div className="pt-2">
                  <div className="text-gray-500">Top disease associations</div>
                  {ot.diseases.slice(0, 4).map((d) => (
                    <div key={d.disease_name} className="flex justify-between text-gray-300">
                      <span className="truncate">{d.disease_name}</span>
                      <span className="text-forge-accent">{d.score.toFixed(2)}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </Panel>

        <Panel title="Structures">
          <div className="max-h-56 space-y-1 overflow-auto">
            {(structures ?? []).map((s: Structure) => (
              <button
                key={s.id}
                onClick={() => {
                  setStructureId(s.id);
                  setPocketCenter(null);
                }}
                className={`flex w-full items-center justify-between rounded border px-2 py-1.5 text-left text-xs ${
                  structureId === s.id
                    ? "border-forge-accent bg-forge-accent/10"
                    : "border-forge-border hover:border-gray-600"
                }`}
              >
                <span className="font-medium text-gray-200">{s.identifier}</span>
                <span className="flex items-center gap-2 text-gray-500">
                  {s.source === "alphafold" ? (
                    <span title="AlphaFold">pLDDT {s.plddt_mean?.toFixed(0) ?? "—"}</span>
                  ) : (
                    <span>{s.resolution ? `${s.resolution} Å` : s.method}</span>
                  )}
                  {s.has_ligand && <span className="text-forge-good">◆lig</span>}
                </span>
              </button>
            ))}
            {structures?.length === 0 && (
              <div className="text-xs text-gray-500">No structures — resolve a target.</div>
            )}
          </div>
        </Panel>

        <Panel
          title="Pockets (P2Rank)"
          right={
            structureId ? (
              <button
                onClick={() => prepMut.mutate(structureId)}
                disabled={prepMut.isPending}
                className="rounded bg-forge-accent px-2 py-1 text-xs font-medium text-black disabled:opacity-50"
              >
                {prepMut.isPending ? "Prepping…" : "Prep + Find Pockets"}
              </button>
            ) : undefined
          }
        >
          <div className="max-h-56 space-y-1 overflow-auto">
            {(pockets ?? []).map((p) => (
              <button
                key={p.id}
                onClick={() =>
                  setPocketCenter([p.center_x ?? 0, p.center_y ?? 0, p.center_z ?? 0])
                }
                className="flex w-full items-center justify-between rounded border border-forge-border px-2 py-1.5 text-left text-xs hover:border-forge-accent"
              >
                <span className="text-gray-200">{p.name ?? `pocket${p.rank}`}</span>
                <span className="text-gray-500">
                  prob {p.probability?.toFixed(2)} · score {p.score?.toFixed(1)}
                </span>
              </button>
            ))}
            {structureId && pockets?.length === 0 && (
              <div className="text-xs text-gray-500">
                No pockets yet — run Prep + Find Pockets.
              </div>
            )}
          </div>
        </Panel>
      </div>

      <div className="col-span-8">
        <Panel title="3D Viewport" className="h-full">
          <div className="h-[76vh]">
            <MolstarViewport
              structureUrl={structureUrl}
              pdbId={effectivePdbId}
              pocket={pocketCenter ? { center: pocketCenter } : null}
            />
          </div>
        </Panel>
      </div>
    </div>
  );
}
