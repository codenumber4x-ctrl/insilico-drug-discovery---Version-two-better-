import { useEffect, useRef } from "react";

import type { TriageRow } from "../api/client";

// Linked SAR scatter via Plotly.js (MIT), loaded from a pinned CDN for Vite
// robustness. Vina affinity vs QED, colored by MPO — the Pareto view.

const PLOTLY_VERSION = "2.35.2";
const CDN_JS = `https://cdn.jsdelivr.net/npm/plotly.js-dist-min@${PLOTLY_VERSION}/plotly.min.js`;

declare global {
  interface Window {
    Plotly?: {
      react: (el: HTMLElement, data: unknown[], layout: unknown, config?: unknown) => void;
      purge: (el: HTMLElement) => void;
    };
  }
}

let plotlyLoader: Promise<void> | null = null;
function loadPlotly(): Promise<void> {
  if (window.Plotly) return Promise.resolve();
  if (plotlyLoader) return plotlyLoader;
  plotlyLoader = new Promise<void>((resolve, reject) => {
    const s = document.createElement("script");
    s.src = CDN_JS;
    s.async = true;
    s.onload = () => resolve();
    s.onerror = () => reject(new Error("Failed to load Plotly"));
    document.head.appendChild(s);
  });
  return plotlyLoader;
}

export default function SarCharts({
  rows,
  onSelect,
}: {
  rows?: TriageRow[];
  onSelect?: (id: string) => void;
}) {
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let cancelled = false;
    const data = (rows ?? []).filter((r) => r.affinity_kcal_mol != null && r.qed != null);

    loadPlotly()
      .then(() => {
        if (cancelled || !ref.current || !window.Plotly) return;
        const trace = {
          x: data.map((r) => r.affinity_kcal_mol),
          y: data.map((r) => r.qed),
          text: data.map((r) => r.name ?? r.inchikey ?? ""),
          customdata: data.map((r) => r.id),
          mode: "markers",
          type: "scattergl",
          marker: {
            size: 11,
            color: data.map((r) => r.mpo ?? 0),
            colorscale: "Viridis",
            cmin: 0,
            cmax: 1,
            showscale: true,
            colorbar: { title: "MPO", tickfont: { color: "#9ca3af" }, titlefont: { color: "#9ca3af" } },
            line: { width: 0.5, color: "#111827" },
          },
        };
        const layout = {
          paper_bgcolor: "rgba(0,0,0,0)",
          plot_bgcolor: "rgba(0,0,0,0)",
          font: { color: "#9ca3af", size: 11 },
          margin: { l: 44, r: 10, t: 10, b: 40 },
          xaxis: { title: "Vina affinity (kcal/mol)", gridcolor: "#1f2937", zeroline: false },
          yaxis: { title: "QED", gridcolor: "#1f2937", range: [0, 1] },
          showlegend: false,
        };
        window.Plotly.react(ref.current, [trace], layout, { displayModeBar: false, responsive: true });

        const el = ref.current as HTMLElement & { on?: (ev: string, cb: (e: unknown) => void) => void };
        el.on?.("plotly_click", (e) => {
          const pts = (e as { points?: { customdata?: string }[] }).points;
          if (pts?.[0]?.customdata) onSelect?.(pts[0].customdata);
        });
      })
      .catch(() => {});

    return () => {
      cancelled = true;
      if (ref.current && window.Plotly) window.Plotly.purge(ref.current);
    };
  }, [rows, onSelect]);

  const hasData = (rows ?? []).some((r) => r.affinity_kcal_mol != null && r.qed != null);
  return (
    <div className="relative h-full w-full">
      <div ref={ref} className="h-full w-full" />
      {!hasData && (
        <div className="pointer-events-none absolute inset-0 flex items-center justify-center text-center text-xs text-gray-500">
          Dock molecules to populate the affinity vs QED Pareto plot
        </div>
      )}
    </div>
  );
}
