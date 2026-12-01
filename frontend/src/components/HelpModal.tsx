import { Modal } from "./Modal";

export function HelpModal({ onClose }: { onClose: () => void }) {
  return (
    <Modal title="OpenForge-CADD — Help & Workflow" onClose={onClose} wide>
      <div className="space-y-5 text-sm text-gray-300">
        <section>
          <h3 className="mb-1 font-medium text-gray-100">Before you start</h3>
          <p className="text-gray-400">
            This GUI is a client for the OpenForge backend. The backend + its
            science workers must be running. The dot in the top-right shows the
            connection: <span className="text-forge-good">green</span> = online,
            <span className="text-forge-bad"> red</span> = offline. If it is red,
            start the stack:
          </p>
          <pre className="mt-2 overflow-auto rounded bg-forge-bg p-2 text-[11px] text-gray-300">{`make infra-up      # Postgres + Redis
make api           # the API  (http://localhost:8000)
make worker-dock   # docking / prep worker
make worker-chem   # cheminformatics / ADMET worker
make frontend      # this GUI (http://localhost:5173)`}</pre>
          <p className="mt-2 text-gray-400">
            Or run everything at once with <code className="text-forge-accent">make dev-all</code>.
          </p>
        </section>

        <section>
          <h3 className="mb-1 font-medium text-gray-100">The four tabs</h3>
          <ul className="space-y-2 text-gray-400">
            <li>
              <b className="text-gray-200">Target Studio</b> — search a target by
              gene (ABL1), UniProt (P00519) or PDB (1IEP). Resolve pulls sequence,
              disease links, structures and the AlphaFold fallback. Pick a
              structure → <i>Prep + Find Pockets</i> runs PDBFixer + P2Rank. You
              can also type a PDB id into <i>Quick view</i> to see any structure
              in 3D with no backend flow.
            </li>
            <li>
              <b className="text-gray-200">Design Workspace</b> — type/paste a
              SMILES, hit <i>Evaluate Analog</i> to get RDKit properties and the
              ADMET-AI traffic-light panel. Example molecules are one click away.
            </li>
            <li>
              <b className="text-gray-200">Hit Triage</b> — every scored molecule
              in one table (MPO, docking affinity, ADMET lights, ProLIF contacts),
              a linked affinity-vs-QED Pareto plot, filters, and CSV export. Use
              <i>Import</i> to paste a SMILES/CSV library.
            </li>
            <li>
              <b className="text-gray-200">Pipeline Runner</b> — run a preset
              workflow (filter → ADMET → Human Gate → …). It pauses at the gate so
              you approve candidates, then resumes.
            </li>
          </ul>
        </section>

        <section>
          <h3 className="mb-1 font-medium text-gray-100">Try it in 60 seconds</h3>
          <ol className="list-inside list-decimal space-y-1 text-gray-400">
            <li>Target Studio → search <code className="text-forge-accent">ABL1</code> → Resolve (~20s, live DB calls).</li>
            <li>Pick structure <code className="text-forge-accent">1IEP</code> → Prep + Find Pockets.</li>
            <li>Design Workspace → load the <i>Imatinib</i> example → Evaluate Analog.</li>
            <li>Hit Triage → see the molecule with MPO + ADMET; export CSV.</li>
          </ol>
          <p className="mt-2 text-[11px] text-gray-500">
            Tip: the <code>make benchmark-abl1</code> command runs this whole flow
            headless and checks the redock reproduces the crystal pose (&lt; 2 Å).
          </p>
        </section>
      </div>
    </Modal>
  );
}
