import {
  createColumnHelper,
  flexRender,
  getCoreRowModel,
  getSortedRowModel,
  useReactTable,
  type SortingState,
} from "@tanstack/react-table";
import { useMemo, useState } from "react";

import type { TriageRow } from "../api/client";

export interface SarTableRow extends TriageRow {
  svgUrl?: string;
  selected?: boolean;
}

function num(v: number | null | undefined, digits = 2) {
  return v == null ? "—" : v.toFixed(digits);
}

function Bar({ value, color }: { value?: number | null; color: string }) {
  if (value == null) return <span className="text-gray-600">—</span>;
  const pct = Math.round(Math.max(0, Math.min(1, value)) * 100);
  return (
    <div className="flex items-center gap-2">
      <div className="h-2 w-16 overflow-hidden rounded bg-forge-border">
        <div style={{ width: `${pct}%`, background: color }} className="h-full" />
      </div>
      <span className="w-7 text-[11px] text-gray-400">{value.toFixed(2)}</span>
    </div>
  );
}

// ADMET traffic light: green (safe/low), amber, red (liability/high).
function Light({ v, flip = false }: { v?: number | null; flip?: boolean }) {
  if (v == null) return <span className="text-gray-600">—</span>;
  const risk = flip ? 1 - v : v; // flip: higher is better
  const c = risk < 0.33 ? "#22c55e" : risk < 0.66 ? "#f59e0b" : "#ef4444";
  return (
    <span className="inline-flex items-center gap-1">
      <span className="h-2.5 w-2.5 rounded-full" style={{ background: c }} />
      <span className="text-[11px] text-gray-400">{v.toFixed(2)}</span>
    </span>
  );
}

const col = createColumnHelper<SarTableRow>();

export default function SarTable({
  rows,
  onSelect,
  selectedId,
}: {
  rows: SarTableRow[];
  onSelect?: (r: SarTableRow) => void;
  selectedId?: string | null;
}) {
  const [sorting, setSorting] = useState<SortingState>([{ id: "mpo", desc: true }]);

  const columns = useMemo(
    () => [
      col.accessor("svgUrl", {
        header: "Structure",
        enableSorting: false,
        cell: (c) =>
          c.getValue() ? (
            <img src={c.getValue() as string} alt="2D" className="h-12 w-20 rounded bg-white object-contain" />
          ) : (
            <span className="text-gray-600">—</span>
          ),
      }),
      col.accessor("name", {
        header: "Name",
        cell: (c) => (
          <span className="text-gray-200">
            {c.getValue() ?? c.row.original.inchikey?.slice(0, 12) ?? "—"}
          </span>
        ),
      }),
      col.accessor("mpo", {
        header: "MPO",
        cell: (c) => <Bar value={c.getValue()} color="#38bdf8" />,
      }),
      col.accessor("affinity_kcal_mol", {
        header: "Vina",
        cell: (c) => (
          <span className={c.getValue() != null && (c.getValue() as number) < -9 ? "text-forge-good" : "text-gray-300"}>
            {num(c.getValue(), 1)}
          </span>
        ),
      }),
      col.accessor("qed", { header: "QED", cell: (c) => num(c.getValue()) }),
      col.accessor("sa_score", { header: "SA", cell: (c) => num(c.getValue(), 1) }),
      col.accessor("mw", { header: "MW", cell: (c) => num(c.getValue(), 0) }),
      col.accessor((r) => r.admet?.hERG, {
        id: "herg",
        header: "hERG",
        cell: (c) => <Light v={c.getValue() as number} />,
      }),
      col.accessor((r) => r.admet?.AMES, {
        id: "ames",
        header: "AMES",
        cell: (c) => <Light v={c.getValue() as number} />,
      }),
      col.accessor((r) => r.admet?.BBB_Martins, {
        id: "bbb",
        header: "BBB",
        cell: (c) => <Light v={c.getValue() as number} flip />,
      }),
      col.accessor("synth_solved", {
        header: "Synth",
        cell: (c) =>
          c.getValue() == null ? (
            <span className="text-gray-600">—</span>
          ) : c.getValue() ? (
            <span className="text-forge-good">✓</span>
          ) : (
            <span className="text-forge-warn">✗</span>
          ),
      }),
      col.accessor("origin", {
        header: "Origin",
        cell: (c) => (
          <span className="rounded bg-forge-border px-2 py-0.5 text-[10px] text-gray-300">{c.getValue()}</span>
        ),
      }),
    ],
    [],
  );

  const table = useReactTable({
    data: rows,
    columns,
    state: { sorting },
    onSortingChange: setSorting,
    getCoreRowModel: getCoreRowModel(),
    getSortedRowModel: getSortedRowModel(),
  });

  return (
    <div className="overflow-auto rounded-md border border-forge-border">
      <table className="w-full border-collapse text-sm">
        <thead className="sticky top-0 z-10 bg-forge-panel">
          {table.getHeaderGroups().map((hg) => (
            <tr key={hg.id}>
              {hg.headers.map((h) => (
                <th
                  key={h.id}
                  onClick={h.column.getToggleSortingHandler()}
                  className="cursor-pointer whitespace-nowrap border-b border-forge-border px-3 py-2 text-left font-medium text-gray-400"
                >
                  {flexRender(h.column.columnDef.header, h.getContext())}
                  {{ asc: " ▲", desc: " ▼" }[h.column.getIsSorted() as string] ?? ""}
                </th>
              ))}
            </tr>
          ))}
        </thead>
        <tbody>
          {table.getRowModel().rows.map((r) => (
            <tr
              key={r.id}
              onClick={() => onSelect?.(r.original)}
              className={`cursor-pointer ${
                selectedId === r.original.id ? "bg-forge-accent/10" : "hover:bg-forge-bg/40"
              }`}
            >
              {r.getVisibleCells().map((cell) => (
                <td key={cell.id} className="whitespace-nowrap border-b border-forge-border/50 px-3 py-2">
                  {flexRender(cell.column.columnDef.cell, cell.getContext())}
                </td>
              ))}
            </tr>
          ))}
          {rows.length === 0 && (
            <tr>
              <td colSpan={columns.length} className="px-3 py-8 text-center text-gray-500">
                No molecules yet. Ingest bioactivities or add molecules, then Analyze/Dock.
              </td>
            </tr>
          )}
        </tbody>
      </table>
    </div>
  );
}
