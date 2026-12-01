import { useEffect, useRef, useState } from "react";

// Mol* 3D viewport. Loads the official prebuilt Mol* viewer (MIT) from a pinned
// CDN at runtime. Can load EITHER a backend structure URL OR a PDB id directly
// from RCSB (works with no backend running — useful for exploration/demos).

const MOLSTAR_VERSION = "4.9.0";
const CDN_JS = `https://cdn.jsdelivr.net/npm/molstar@${MOLSTAR_VERSION}/build/viewer/molstar.js`;
const CDN_CSS = `https://cdn.jsdelivr.net/npm/molstar@${MOLSTAR_VERSION}/build/viewer/molstar.css`;

export interface MolstarViewportProps {
  structureUrl?: string;
  pdbId?: string;
  format?: "pdb" | "mmcif";
  poseUrl?: string | null;
  pocket?: { center: [number, number, number] } | null;
}

interface MolstarViewer {
  loadStructureFromUrl: (url: string, format: string, isBinary: boolean) => Promise<void>;
  loadPdb: (pdbId: string) => Promise<void>;
  dispose?: () => void;
}

declare global {
  interface Window {
    molstar?: {
      Viewer: { create: (t: HTMLElement, o: Record<string, unknown>) => Promise<MolstarViewer> };
    };
  }
}

let loader: Promise<void> | null = null;
function loadMolstar(): Promise<void> {
  if (window.molstar) return Promise.resolve();
  if (loader) return loader;
  loader = new Promise<void>((resolve, reject) => {
    if (!document.querySelector("link[data-molstar]")) {
      const link = document.createElement("link");
      link.rel = "stylesheet";
      link.href = CDN_CSS;
      link.dataset.molstar = "1";
      document.head.appendChild(link);
    }
    const s = document.createElement("script");
    s.src = CDN_JS;
    s.async = true;
    s.onload = () => resolve();
    s.onerror = () => reject(new Error("Could not load Mol* (check network / CDN access)"));
    document.head.appendChild(s);
  });
  return loader;
}

export default function MolstarViewport({
  structureUrl,
  pdbId,
  format = "pdb",
  poseUrl,
  pocket,
}: MolstarViewportProps) {
  const hostRef = useRef<HTMLDivElement>(null);
  const viewerRef = useRef<MolstarViewer | null>(null);
  const [status, setStatus] = useState<"init" | "ready" | "loading" | "error">("init");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        await loadMolstar();
        if (cancelled || !hostRef.current || !window.molstar) return;
        const viewer = await window.molstar.Viewer.create(hostRef.current, {
          layoutIsExpanded: false,
          layoutShowControls: false,
          layoutShowSequence: true,
          viewportShowExpand: true,
          pdbProvider: "rcsb",
        });
        if (cancelled) return viewer.dispose?.();
        viewerRef.current = viewer;
        setStatus("ready");
      } catch (e) {
        setError(e instanceof Error ? e.message : String(e));
        setStatus("error");
      }
    })();
    return () => {
      cancelled = true;
      viewerRef.current?.dispose?.();
      viewerRef.current = null;
    };
  }, []);

  // Load structure (URL takes precedence over pdbId), then overlay a pose.
  useEffect(() => {
    const v = viewerRef.current;
    if (status === "init" || status === "error" || !v) return;
    if (!structureUrl && !pdbId) return;
    setStatus("loading");
    const load = structureUrl
      ? v.loadStructureFromUrl(structureUrl, format, false)
      : v.loadPdb(pdbId!);
    load
      .then(async () => {
        if (poseUrl) {
          try {
            await v.loadStructureFromUrl(poseUrl, "sdf", false);
          } catch {
            /* pose overlay optional */
          }
        }
        setStatus("ready");
      })
      .catch((e) => {
        setError(e instanceof Error ? e.message : String(e));
        setStatus("error");
      });
  }, [structureUrl, pdbId, poseUrl, format, status === "init"]);

  return (
    <div className="relative h-full w-full overflow-hidden rounded-md border border-forge-border bg-black/40">
      <div ref={hostRef} className="absolute inset-0" />
      {status !== "error" && !structureUrl && !pdbId && (
        <div className="pointer-events-none absolute inset-0 flex items-center justify-center text-sm text-gray-500">
          Pick a structure, or load a PDB id to view it in 3D
        </div>
      )}
      {status === "loading" && (
        <div className="absolute bottom-2 left-2 rounded bg-black/70 px-2 py-1 text-xs text-gray-300">
          Loading 3D structure…
        </div>
      )}
      {pocket && (
        <div className="absolute right-2 top-2 rounded bg-black/70 px-2 py-1 text-[11px] text-forge-accent">
          Pocket @ ({pocket.center.map((c) => c.toFixed(1)).join(", ")})
        </div>
      )}
      {status === "error" && (
        <div className="absolute inset-0 flex items-center justify-center p-4 text-center text-xs text-forge-bad">
          Mol* error: {error}
        </div>
      )}
    </div>
  );
}
