import "ketcher-react/dist/index.css";

import type { Ketcher } from "ketcher-core";
import { Editor } from "ketcher-react";
import { StandaloneStructServiceProvider } from "ketcher-standalone";
import { Component, type ReactNode, useEffect, useRef, useState } from "react";

// EPAM Ketcher 2D sketcher (Apache-2.0), running fully client-side via the
// standalone Indigo WASM service — no backend needed. Falls back to a plain
// SMILES editor if Ketcher fails to initialise in this environment.

export interface KetcherEditorProps {
  smiles?: string;
  previewSvg?: string | null;
  onChange?: (smiles: string) => void;
}

let structServiceProvider: StandaloneStructServiceProvider | null = null;
try {
  structServiceProvider = new StandaloneStructServiceProvider();
} catch {
  structServiceProvider = null;
}

/** Catches render-time failures from Ketcher and shows the fallback editor. */
class Boundary extends Component<{ fallback: ReactNode; children: ReactNode }, { err: boolean }> {
  state = { err: false };
  static getDerivedStateFromError() {
    return { err: true };
  }
  render() {
    return this.state.err ? this.props.fallback : this.props.children;
  }
}

function SmilesFallback({ smiles = "", previewSvg, onChange }: KetcherEditorProps) {
  const [value, setValue] = useState(smiles);
  useEffect(() => setValue(smiles), [smiles]);
  return (
    <div className="flex h-full flex-col gap-3">
      <div className="flex-1 rounded-md border border-forge-border bg-white p-2">
        {previewSvg ? (
          <div className="flex h-full items-center justify-center" dangerouslySetInnerHTML={{ __html: previewSvg }} />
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

function KetcherCanvas({ smiles = "", onChange }: KetcherEditorProps) {
  const ketcherRef = useRef<Ketcher | null>(null);

  // Push external SMILES changes into the canvas.
  useEffect(() => {
    const k = ketcherRef.current;
    if (k && smiles) k.setMolecule(smiles).catch(() => undefined);
  }, [smiles]);

  if (!structServiceProvider) {
    return <SmilesFallback smiles={smiles} onChange={onChange} />;
  }

  return (
    <div className="ketcher-host h-full overflow-hidden rounded-md border border-forge-border bg-white">
      <Editor
        staticResourcesUrl=""
        structServiceProvider={structServiceProvider}
        errorHandler={() => undefined}
        onInit={(ketcher: Ketcher) => {
          ketcherRef.current = ketcher;
          if (smiles) ketcher.setMolecule(smiles).catch(() => undefined);
          try {
            ketcher.editor.subscribe("change", async () => {
              try {
                const smi = await ketcher.getSmiles();
                if (smi) onChange?.(smi);
              } catch {
                /* transient */
              }
            });
          } catch {
            /* older API */
          }
        }}
      />
    </div>
  );
}

export default function KetcherEditor(props: KetcherEditorProps) {
  return (
    <Boundary fallback={<SmilesFallback {...props} />}>
      <KetcherCanvas {...props} />
    </Boundary>
  );
}
