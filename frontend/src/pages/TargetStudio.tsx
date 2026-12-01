import { useState } from "react";

import MolstarViewport from "../components/MolstarViewport";
import { Panel } from "../components/Panel";

// Tab 1 — Target Studio (Maestro + AlphaFold DB style):
// target search, Open Targets/UniProt summary, PDB/AlphaFold picker,
// one-click PDBFixer + P2Rank, Mol* viewport with clickable pockets + box.
export default function TargetStudio() {
  const [query, setQuery] = useState("ABL1");

  return (
    <div className="grid grid-cols-12 gap-4">
      <div className="col-span-4 space-y-4">
        <Panel title="Target Search">
          <div className="flex gap-2">
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Gene (ABL1), UniProt (P00519), or PDB (1IEP)"
              className="flex-1 rounded border border-forge-border bg-forge-bg px-3 py-2 text-sm outline-none focus:border-forge-accent"
            />
            <button className="rounded bg-forge-accent px-3 py-2 text-sm font-medium text-black hover:opacity-90">
              Resolve
            </button>
          </div>
          <p className="mt-2 text-xs text-gray-500">
            Connectors (Open Targets · UniProt · RCSB · AlphaFold DB · ChEMBL ·
            BindingDB) are wired in Milestone 2.
          </p>
        </Panel>

        <Panel title="Structure Picker">
          <div className="text-sm text-gray-400">
            Experimental structures (sorted by resolution + ligand presence) and
            the AlphaFold fallback appear here, each with a one-click
            <span className="text-gray-200"> Prep (PDBFixer) </span> and
            <span className="text-gray-200"> Find Pockets (P2Rank) </span> action.
          </div>
        </Panel>

        <Panel title="Pockets (P2Rank)">
          <div className="text-sm text-gray-400">
            Ranked pockets with score/probability and docking-box preview.
          </div>
        </Panel>
      </div>

      <div className="col-span-8">
        <Panel title="3D Viewport" className="h-full">
          <div className="h-[70vh]">
            <MolstarViewport />
          </div>
        </Panel>
      </div>
    </div>
  );
}
