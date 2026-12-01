import { ComingSoon } from "./Panel";

// EPAM Ketcher 2D editor synced with SMILES/MOL. Wired with `ketcher-react`
// + `ketcher-standalone` in Milestone 3.
export interface KetcherEditorProps {
  smiles?: string;
  onChange?: (smiles: string) => void;
}

export default function KetcherEditor(_: KetcherEditorProps) {
  return <ComingSoon what="Ketcher 2D Editor" milestone="Milestone 3" />;
}
