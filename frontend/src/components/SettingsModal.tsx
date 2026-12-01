import { setSettings, useSettings } from "../lib/settings";
import { Modal } from "./Modal";

export function SettingsModal({ onClose }: { onClose: () => void }) {
  const s = useSettings();
  return (
    <Modal title="Settings" onClose={onClose}>
      <div className="space-y-5 text-sm">
        <label className="block">
          <span className="text-gray-300">Docking exhaustiveness</span>
          <p className="mb-1 text-[11px] text-gray-500">
            Higher = more thorough but slower. 8 is the fast laptop default.
          </p>
          <input
            type="range" min={1} max={32} step={1}
            value={s.dockingExhaustiveness}
            onChange={(e) => setSettings({ dockingExhaustiveness: Number(e.target.value) })}
            className="w-full accent-forge-accent"
          />
          <span className="text-xs text-gray-400">{s.dockingExhaustiveness}</span>
        </label>

        <label className="flex items-center justify-between">
          <div>
            <span className="text-gray-300">Auto-analyze new molecules</span>
            <p className="text-[11px] text-gray-500">Run RDKit + ADMET right after adding.</p>
          </div>
          <input
            type="checkbox" checked={s.autoAnalyzeOnAdd}
            onChange={(e) => setSettings({ autoAnalyzeOnAdd: e.target.checked })}
            className="h-4 w-4 accent-forge-accent"
          />
        </label>

        <label className="block">
          <span className="text-gray-300">Default target (search box seed)</span>
          <input
            value={s.defaultTarget}
            onChange={(e) => setSettings({ defaultTarget: e.target.value })}
            className="mt-1 w-full rounded border border-forge-border bg-forge-bg px-3 py-2 text-sm outline-none focus:border-forge-accent"
          />
        </label>

        <p className="text-[11px] text-gray-500">
          Settings are stored in this browser only.
        </p>
      </div>
    </Modal>
  );
}
