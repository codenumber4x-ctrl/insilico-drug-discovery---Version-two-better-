import { useQuery } from "@tanstack/react-query";
import { Beaker, FlaskConical, GitBranch, HelpCircle, Settings, Table2 } from "lucide-react";
import { useState } from "react";
import { NavLink, Outlet } from "react-router-dom";

import { api } from "./api/client";
import { HelpModal } from "./components/HelpModal";
import { SettingsModal } from "./components/SettingsModal";

const TABS = [
  { to: "/target-studio", label: "Target Studio", icon: Beaker },
  { to: "/design", label: "Design Workspace", icon: FlaskConical },
  { to: "/triage", label: "Hit Triage", icon: Table2 },
  { to: "/pipelines", label: "Pipeline Runner", icon: GitBranch },
];

function useHealth() {
  return useQuery({
    queryKey: ["health"],
    queryFn: api.health,
    refetchInterval: 5000,
    retry: false,
  });
}

function OfflineBanner() {
  const { isError } = useHealth();
  if (!isError) return null;
  return (
    <div className="flex items-center justify-center gap-2 bg-forge-bad/20 px-4 py-2 text-center text-xs text-forge-bad">
      <span className="font-medium">Backend not reachable.</span>
      <span className="text-forge-bad/80">
        Start it with <code className="rounded bg-black/30 px-1">make api</code> (and
        <code className="mx-1 rounded bg-black/30 px-1">make worker-dock</code>/
        <code className="rounded bg-black/30 px-1">worker-chem</code>), or
        <code className="mx-1 rounded bg-black/30 px-1">make dev-all</code>. See Help (?).
      </span>
    </div>
  );
}

function HealthBadge() {
  const { data, isError } = useHealth();
  const ok = !isError && data?.status === "ok";
  return (
    <div className="flex items-center gap-2 text-xs">
      <span className={`h-2 w-2 rounded-full ${ok ? "bg-forge-good" : "bg-forge-bad"}`} />
      <span className="text-gray-400">
        {ok ? `online · RDKit ${data?.rdkit ? "✓" : "—"}` : "offline"}
      </span>
    </div>
  );
}

export default function App() {
  const [help, setHelp] = useState(false);
  const [settings, setSettings] = useState(false);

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
        <div className="flex items-center gap-4">
          <HealthBadge />
          <button onClick={() => setSettings(true)} className="text-gray-400 hover:text-gray-200" title="Settings">
            <Settings size={18} />
          </button>
          <button onClick={() => setHelp(true)} className="text-gray-400 hover:text-gray-200" title="Help">
            <HelpCircle size={18} />
          </button>
        </div>
      </header>

      <OfflineBanner />

      <nav className="flex gap-1 border-b border-forge-border bg-forge-panel px-3">
        {TABS.map(({ to, label, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            className={({ isActive }) =>
              `flex items-center gap-2 border-b-2 px-4 py-2.5 text-sm transition ${
                isActive ? "border-forge-accent text-white" : "border-transparent text-gray-400 hover:text-gray-200"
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

      {help && <HelpModal onClose={() => setHelp(false)} />}
      {settings && <SettingsModal onClose={() => setSettings(false)} />}
    </div>
  );
}
