// Per-browser settings persisted to localStorage. Safe to read before the
// backend is up; defaults are sensible for a laptop run.
import { useSyncExternalStore } from "react";

export interface Settings {
  dockingExhaustiveness: number; // Vina exhaustiveness (8 = fast laptop default)
  autoAnalyzeOnAdd: boolean; // run RDKit+ADMET right after adding a molecule
  defaultTarget: string; // seed for the Target Studio search box
}

const KEY = "openforge.settings.v1";
const DEFAULTS: Settings = {
  dockingExhaustiveness: 8,
  autoAnalyzeOnAdd: false,
  defaultTarget: "ABL1",
};

function read(): Settings {
  try {
    const raw = localStorage.getItem(KEY);
    return raw ? { ...DEFAULTS, ...JSON.parse(raw) } : DEFAULTS;
  } catch {
    return DEFAULTS;
  }
}

let current = read();
const listeners = new Set<() => void>();

export function getSettings(): Settings {
  return current;
}

export function setSettings(patch: Partial<Settings>): void {
  current = { ...current, ...patch };
  try {
    localStorage.setItem(KEY, JSON.stringify(current));
  } catch {
    /* ignore quota/private-mode errors */
  }
  listeners.forEach((l) => l());
}

export function useSettings(): Settings {
  return useSyncExternalStore(
    (cb) => {
      listeners.add(cb);
      return () => listeners.delete(cb);
    },
    getSettings,
    getSettings,
  );
}
