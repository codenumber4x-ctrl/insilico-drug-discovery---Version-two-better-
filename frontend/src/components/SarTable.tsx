import {
  createColumnHelper,
  flexRender,
  getCoreRowModel,
  getSortedRowModel,
  useReactTable,
  type SortingState,
} from "@tanstack/react-table";
import { useMemo, useState } from "react";

import type { Molecule } from "../api/client";

export interface SarRow extends Molecule {
  mpo?: number; // 0..1 desirability
  gate?: "pending" | "approved" | "rejected";
  svgUrl?: string;
}

function MpoBar({ value }: { value?: number }) {
  if (value == null) return <span className="text-gray-600">—</span>;
  const pct = Math.round(value * 100);
  const color = value > 0.66 ? "#22c55e" : value > 0.33 ? "#f59e0b" : "#ef4444";
  return (
    <div className="flex items-center gap-2">
      <div className="h-2 w-20 overflow-hidden rounded bg-forge-border">
        <div style={{ width: `${pct}%`, background: color }} className="h-full" />
      </div>
      <span className="w-8 text-xs text-gray-400">{pct}</span>
    </div>
  );
}

function GateBadge({ gate }: { gate?: SarRow["gate"] }) {
  const map = {
    approved: "bg-forge-good/20 text-forge-good",
    rejected: "bg-forge-bad/20 text-forge-bad",
    pending: "bg-forge-warn/20 text-forge-warn",
  } as const;
  const g = gate ?? "pending";
  return (
    <span className={`rounded px-2 py-0.5 text-[10px] uppercase ${map[g]}`}>{g}</span>
  );
}

const col = createColumnHelper<SarRow>();

export default function SarTable({ rows }: { rows: SarRow[] }) {
  const [sorting, setSorting] = useState<SortingState>([]);

  const columns = useMemo(
    () => [
      col.accessor("svgUrl", {
        header: "Structure",
        enableSorting: false,
        cell: (c) =>
          c.getValue() ? (
            <img
              src={c.getValue() as string}
              alt="2D"
              className="h-14 w-24 rounded bg-white object-contain"
            />
          ) : (
            <span className="text-gray-600">—</span>
          ),
      }),
      col.accessor("name", {
        header: "Name",
        cell: (c) => c.getValue() ?? c.row.original.inchikey?.slice(0, 10) ?? "—",
      }),
      col.accessor((r) => (r.descriptors?.mw as number) ?? null, {
        id: "mw",
        header: "MW",
        cell: (c) => (c.getValue() == null ? "—" : (c.getValue() as number).toFixed(0)),
      }),
      col.accessor((r) => (r.descriptors?.clogp as number) ?? null, {
        id: "clogp",
        header: "cLogP",
        cell: (c) => (c.getValue() == null ? "—" : (c.getValue() as number).toFixed(1)),
      }),
      col.accessor((r) => (r.descriptors?.qed as number) ?? null, {
        id: "qed",
        header: "QED",
        cell: (c) => (c.getValue() == null ? "—" : (c.getValue() as number).toFixed(2)),
      }),
      col.accessor("mpo", { header: "MPO", cell: (c) => <MpoBar value={c.getValue()} /> }),
      col.accessor("origin", {
        header: "Origin",
        cell: (c) => (
          <span className="rounded bg-forge-border px-2 py-0.5 text-[10px] text-gray-300">
            {c.getValue()}
          </span>
        ),
      }),
      col.accessor("gate", {
        header: "Gate",
        cell: (c) => <GateBadge gate={c.getValue()} />,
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
        <thead className="sticky top-0 bg-forge-panel">
          {table.getHeaderGroups().map((hg) => (
            <tr key={hg.id}>
              {hg.headers.map((h) => (
                <th
                  key={h.id}
                  onClick={h.column.getToggleSortingHandler()}
                  className="cursor-pointer border-b border-forge-border px-3 py-2 text-left font-medium text-gray-400"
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
            <tr key={r.id} className="hover:bg-forge-bg/40">
              {r.getVisibleCells().map((cell) => (
                <td key={cell.id} className="border-b border-forge-border/50 px-3 py-2">
                  {flexRender(cell.column.columnDef.cell, cell.getContext())}
                </td>
              ))}
            </tr>
          ))}
          {rows.length === 0 && (
            <tr>
              <td colSpan={columns.length} className="px-3 py-8 text-center text-gray-500">
                No molecules yet. Add some in the Design Workspace or import a library.
              </td>
            </tr>
          )}
        </tbody>
      </table>
    </div>
  );
}
