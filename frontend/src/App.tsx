import { useQuery } from "@tanstack/react-query";
import { Beaker, FlaskConical, GitBranch, Table2 } from "lucide-react";
import { NavLink, Outlet } from "react-router-dom";

import { api } from "./api/client";

const TABS = [
  { to: "/target-studio", label: "Target Studio", icon: Beaker },
  { to: "/design", label: "Design Workspace", icon: FlaskConical },
  { to: "/triage", label: "Hit Triage", icon: Table2 },
  { to: "/pipelines", label: "Pipeline Runner", icon: GitBranch },
];

function HealthBadge() {
  const { data, isError } = useQuery({
    queryKey: ["health"],
    queryFn: api.health,
    refetchInterval: 10000,
  });
  const ok = !isError && data?.status === "ok";
  return (
    <div className="flex items-center gap-2 text-xs">
      <span
        className={`h-2 w-2 rounded-full ${ok ? "bg-forge-good" : "bg-forge-bad"}`}
      />
      <span className="text-gray-400">
        {ok ? `API online · RDKit ${data?.rdkit ? "✓" : "—"}` : "API offline"}
      </span>
    </div>
  );
}

export default function App() {
  return (
    <div className="flex h-full flex-col">
      <header className="flex items-center justify-between border-b border-forge-border bg-forge-panel px-5 py-3">
        <div className="flex items-center gap-3">
          <div className="text-lg font-semibold tracking-tight">
            OpenForge<span className="text-forge-accent">-CADD</span>
          </div>
          <span className="rounded bg-forge-border px-2 py-0.5 text-[10px] uppercase tracking-wider text-gray-400">
            laptop workbench
          </span>
        </div>
        <HealthBadge />
      </header>

      <nav className="flex gap-1 border-b border-forge-border bg-forge-panel px-3">
        {TABS.map(({ to, label, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            className={({ isActive }) =>
              `flex items-center gap-2 border-b-2 px-4 py-2.5 text-sm transition ${
                isActive
                  ? "border-forge-accent text-white"
                  : "border-transparent text-gray-400 hover:text-gray-200"
              }`
            }
          >
            <Icon size={16} />
            {label}
          </NavLink>
        ))}
      </nav>

      <main className="min-h-0 flex-1 overflow-auto p-5">
        <Outlet />
      </main>
    </div>
  );
}
