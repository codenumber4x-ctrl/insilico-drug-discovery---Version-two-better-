import { useEffect, useState } from "react";

// 2D structure editor. Full EPAM Ketcher (ketcher-react + ketcher-standalone)
// mounts here; until that heavy bundle is wired, this provides a functional
// SMILES-driven editor synced with the parent, with a live server-rendered
// RDKit depiction.
export interface KetcherEditorProps {
  smiles?: string;
  previewSvg?: string | null;
  onChange?: (smiles: string) => void;
}

export default function KetcherEditor({ smiles = "", previewSvg, onChange }: KetcherEditorProps) {
  const [value, setValue] = useState(smiles);
  useEffect(() => setValue(smiles), [smiles]);

  return (
    <div className="flex h-full flex-col gap-3">
      <div className="flex-1 rounded-md border border-forge-border bg-white p-2">
        {previewSvg ? (
          <div
            className="flex h-full items-center justify-center"
            // server-rendered RDKit SVG (trusted backend content)
            dangerouslySetInnerHTML={{ __html: previewSvg }}
          />
        ) : (
          <div className="flex h-full items-center justify-center text-sm text-gray-400">
            Enter a SMILES below to render the 2D structure
          </div>
        )}
      </div>
      <div>
        <label className="mb-1 block text-xs text-gray-500">SMILES</label>
        <textarea
          value={value}
          onChange={(e) => setValue(e.target.value)}
          onBlur={() => onChange?.(value)}
          rows={2}
          spellCheck={false}
          className="w-full resize-none rounded border border-forge-border bg-forge-bg px-3 py-2 font-mono text-xs text-gray-200 outline-none focus:border-forge-accent"
          placeholder="e.g. CC(=O)Oc1ccccc1C(=O)O"
        />
      </div>
    </div>
  );
}
