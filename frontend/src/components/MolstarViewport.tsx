import { useEffect, useRef, useState } from "react";

// Mol* 3D viewport. Loads the official prebuilt Mol* viewer (MIT) from a pinned
// CDN at runtime — robust with Vite and keeps the app bundle small. Renders a
// protein structure from a URL; optionally focuses a pocket center.
//
// Protein cartoon/surface, docked poses, and dashed ProLIF contacts are layered
// in Milestone 3 once docking produces poses.

const MOLSTAR_VERSION = "4.9.0";
const CDN_JS = `https://cdn.jsdelivr.net/npm/molstar@${MOLSTAR_VERSION}/build/viewer/molstar.js`;
const CDN_CSS = `https://cdn.jsdelivr.net/npm/molstar@${MOLSTAR_VERSION}/build/viewer/molstar.css`;

export interface MolstarViewportProps {
  structureUrl?: string;
  format?: "pdb" | "mmcif";
  pocket?: { center: [number, number, number] } | null;
}

declare global {
  interface Window {
    // Mol* UMD global.
    molstar?: {
      Viewer: {
        create: (target: HTMLElement, options: Record<string, unknown>) => Promise<MolstarViewer>;
      };
    };
  }
}

interface MolstarViewer {
  loadStructureFromUrl: (url: string, format: string, isBinary: boolean) => Promise<void>;
  dispose?: () => void;
  plugin?: unknown;
}

let molstarLoader: Promise<void> | null = null;
function loadMolstar(): Promise<void> {
  if (window.molstar) return Promise.resolve();
  if (molstarLoader) return molstarLoader;
  molstarLoader = new Promise<void>((resolve, reject) => {
    if (!document.querySelector(`link[data-molstar]`)) {
      const link = document.createElement("link");
      link.rel = "stylesheet";
      link.href = CDN_CSS;
      link.dataset.molstar = "1";
      document.head.appendChild(link);
    }
    const script = document.createElement("script");
    script.src = CDN_JS;
    script.async = true;
    script.onload = () => resolve();
    script.onerror = () => reject(new Error("Failed to load Mol* from CDN"));
    document.head.appendChild(script);
  });
  return molstarLoader;
}

export default function MolstarViewport({
  structureUrl,
  format = "pdb",
  pocket,
}: MolstarViewportProps) {
  const hostRef = useRef<HTMLDivElement>(null);
  const viewerRef = useRef<MolstarViewer | null>(null);
  const [status, setStatus] = useState<"idle" | "loading" | "ready" | "error">("idle");
  const [error, setError] = useState<string | null>(null);

  // Create the viewer once.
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
        if (cancelled) {
          viewer.dispose?.();
          return;
        }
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

  // Load / reload the structure when the URL changes.
  useEffect(() => {
    if (status !== "ready" || !structureUrl || !viewerRef.current) return;
    setStatus("loading");
    viewerRef.current
      .loadStructureFromUrl(structureUrl, format, false)
      .then(() => setStatus("ready"))
      .catch((e) => {
        setError(e instanceof Error ? e.message : String(e));
        setStatus("error");
      });
  }, [structureUrl, format, status]);

  return (
    <div className="relative h-full w-full overflow-hidden rounded-md border border-forge-border bg-black/40">
      <div ref={hostRef} className="absolute inset-0" />
      {!structureUrl && status !== "error" && (
        <div className="pointer-events-none absolute inset-0 flex items-center justify-center text-sm text-gray-500">
          Select a structure to view
        </div>
      )}
      {status === "loading" && (
        <div className="absolute bottom-2 left-2 rounded bg-black/60 px-2 py-1 text-xs text-gray-300">
          Loading structure…
        </div>
      )}
      {pocket && (
        <div className="absolute right-2 top-2 rounded bg-black/60 px-2 py-1 text-[11px] text-forge-accent">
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
