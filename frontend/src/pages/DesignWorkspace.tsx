import KetcherEditor from "../components/KetcherEditor";
import MolstarViewport from "../components/MolstarViewport";
import { Panel } from "../components/Panel";

// Tab 2 — 3D Design & Sketch Workspace (MolView + Maestro + Rowan style):
// left Ketcher 2D, center Mol* 3D, right ProLIF barcode + ADMET traffic lights
// + AiZynthFinder route tree.
export default function DesignWorkspace() {
  return (
    <div className="grid grid-cols-12 gap-4">
      <div className="col-span-4">
        <Panel
          title="2D Sketch (Ketcher)"
          right={
            <button className="rounded bg-forge-accent px-2.5 py-1 text-xs font-medium text-black">
              Evaluate Analog
            </button>
          }
          className="h-full"
        >
          <div className="h-[72vh]">
            <KetcherEditor />
          </div>
        </Panel>
      </div>

      <div className="col-span-5">
        <Panel title="3D Pose (Mol*)" className="h-full">
          <div className="h-[72vh]">
            <MolstarViewport />
          </div>
        </Panel>
      </div>

      <div className="col-span-3 space-y-4">
        <Panel title="ProLIF Interactions">
          <div className="text-xs text-gray-500">
            Residue interaction barcode (HBD/HBA/hydrophobic/π/ionic) · Milestone 3
          </div>
        </Panel>
        <Panel title="ADMET-AI">
          <div className="text-xs text-gray-500">
            Traffic-light DrugBank percentiles (BBB, hERG, AMES, DILI, CYP…) ·
            Milestone 3
          </div>
        </Panel>
        <Panel title="Retrosynthesis">
          <div className="text-xs text-gray-500">
            AiZynthFinder route tree · Milestone 4
          </div>
        </Panel>
      </div>
    </div>
  );
}
