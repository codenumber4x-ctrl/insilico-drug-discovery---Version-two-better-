// Typed REST client for the OpenForge-CADD backend.
// All calls go through the Vite dev proxy ("/api" -> backend :8000).

const BASE = "/api";

export interface Project {
  id: string;
  name: string;
  description?: string | null;
}

export interface Target {
  id: string;
  project_id: string;
  gene_symbol?: string | null;
  uniprot_id?: string | null;
  organism?: string | null;
  annotations: Record<string, unknown>;
}

export interface Molecule {
  id: string;
  project_id: string;
  name?: string | null;
  smiles: string;
  inchikey?: string | null;
  origin: string;
  descriptors: Record<string, unknown>;
  svg_artifact_key?: string | null;
}

export interface MoleculeScore {
  id: string;
  molecule_id: string;
  tool: string;
  key: string;
  value_num?: number | null;
  value_json?: Record<string, unknown> | null;
}

export interface ToolSpec {
  name: string;
  label: string;
  category: string;
  phase: "phase1" | "phase2";
  env: string;
  license: string;
  requires_gpu: boolean;
  enabled: boolean;
  description: string;
}

export interface Structure {
  id: string;
  target_id: string;
  source: "rcsb" | "alphafold" | "uploaded";
  identifier: string;
  title?: string | null;
  resolution?: number | null;
  method?: string | null;
  has_ligand: boolean;
  plddt_mean?: number | null;
  prepared_artifact_key?: string | null;
}

export interface Pocket {
  id: string;
  structure_id: string;
  rank: number;
  name?: string | null;
  score?: number | null;
  probability?: number | null;
  center_x?: number | null;
  center_y?: number | null;
  center_z?: number | null;
  size_x?: number | null;
  size_y?: number | null;
  size_z?: number | null;
  residues: unknown[];
}

export interface Job {
  id: string;
  tool: string;
  status: string;
  gate_status?: string | null;
  queue: string;
  progress: number;
  result: Record<string, unknown>;
  error?: string | null;
  run_id?: string | null;
}

export interface TriageRow {
  id: string;
  name?: string | null;
  smiles: string;
  inchikey?: string | null;
  origin: string;
  mw?: number | null;
  clogp?: number | null;
  qed?: number | null;
  sa_score?: number | null;
  affinity_kcal_mol?: number | null;
  admet: Record<string, number | null>;
  prolif_residues: string[];
  synth_solved?: boolean | null;
  mpo?: number | null;
  desirabilities: Record<string, number>;
}

export interface PipelineRun {
  id: string;
  project_id: string;
  name: string;
  status: string;
  dag: Record<string, unknown>;
  params: Record<string, unknown>;
  state: Record<string, unknown>;
}

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`${res.status} ${res.statusText}: ${text}`);
  }
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

export const api = {
  health: () => req<{ status: string; rdkit: boolean }>("/health"),

  // projects
  listProjects: () => req<Project[]>("/projects"),
  createProject: (body: { name: string; description?: string }) =>
    req<Project>("/projects", { method: "POST", body: JSON.stringify(body) }),
  getProject: (id: string) => req<Project>(`/projects/${id}`),

  // targets
  listTargets: (pid: string) => req<Target[]>(`/projects/${pid}/targets`),
  createTarget: (
    pid: string,
    body: { gene_symbol?: string; uniprot_id?: string; pdb_id?: string },
    resolve = true,
  ) =>
    req<Target>(`/projects/${pid}/targets?resolve=${resolve}`, {
      method: "POST",
      body: JSON.stringify(body),
    }),
  getTarget: (pid: string, tid: string) => req<Target>(`/projects/${pid}/targets/${tid}`),
  listStructures: (pid: string, tid: string) =>
    req<Structure[]>(`/projects/${pid}/targets/${tid}/structures`),
  listPockets: (pid: string, tid: string, sid: string) =>
    req<Pocket[]>(`/projects/${pid}/targets/${tid}/structures/${sid}/pockets`),
  prepareStructure: (pid: string, tid: string, sid: string) =>
    req<{ prepared_artifact_key: string; n_pockets?: number }>(
      `/projects/${pid}/targets/${tid}/structures/${sid}/prepare`,
      { method: "POST" },
    ),
  coordinatesUrl: (pid: string, tid: string, sid: string) =>
    `${BASE}/projects/${pid}/targets/${tid}/structures/${sid}/coordinates`,
  ingestBioactivities: (pid: string, tid: string) =>
    req<{ molecules: number; assays: number }>(
      `/projects/${pid}/targets/${tid}/bioactivities`,
      { method: "POST" },
    ),

  // molecules
  listMolecules: (pid: string) => req<Molecule[]>(`/projects/${pid}/molecules`),
  createMolecule: (pid: string, body: { smiles: string; name?: string }) =>
    req<Molecule>(`/projects/${pid}/molecules`, {
      method: "POST",
      body: JSON.stringify(body),
    }),
  createMoleculesBatch: (pid: string, smiles_list: string[]) =>
    req<Molecule[]>(`/projects/${pid}/molecules/batch`, {
      method: "POST",
      body: JSON.stringify({ smiles_list }),
    }),
  moleculeScores: (pid: string, mid: string) =>
    req<MoleculeScore[]>(`/projects/${pid}/molecules/${mid}/scores`),
  moleculeSvgUrl: (pid: string, mid: string) =>
    `${BASE}/projects/${pid}/molecules/${mid}/svg`,

  // triage
  triage: (pid: string) => req<TriageRow[]>(`/projects/${pid}/triage`),
  analyzeMolecule: (pid: string, mid: string) =>
    req<Record<string, unknown>>(`/projects/${pid}/molecules/${mid}/analyze`, {
      method: "POST",
    }),
  dockMolecule: (pid: string, mid: string, structureId: string, pocketId: string) =>
    req<{ best_affinity: number; prolif?: { residues: string[]; by_type: Record<string, number> } }>(
      `/projects/${pid}/molecules/${mid}/dock?structure_id=${structureId}&pocket_id=${pocketId}`,
      { method: "POST" },
    ),

  // tools / jobs / pipelines
  listTools: () => req<ToolSpec[]>("/tools"),
  startRun: (pid: string, rid: string) =>
    req<PipelineRun>(`/projects/${pid}/pipelines/${rid}/start`, { method: "POST" }),
  gateDecision: (
    pid: string,
    rid: string,
    body: { node_id: string; approved_molecule_ids: string[]; rejected_molecule_ids?: string[] },
  ) =>
    req<PipelineRun>(`/projects/${pid}/pipelines/${rid}/gate`, {
      method: "POST",
      body: JSON.stringify(body),
    }),
  listJobs: (params?: { run_id?: string; project_id?: string }) => {
    const q = new URLSearchParams(params as Record<string, string>).toString();
    return req<Job[]>(`/jobs${q ? `?${q}` : ""}`);
  },
  listRuns: (pid: string) => req<PipelineRun[]>(`/projects/${pid}/pipelines`),
  createRun: (pid: string, body: { name: string; dag?: object; params?: object }) =>
    req<PipelineRun>(`/projects/${pid}/pipelines`, {
      method: "POST",
      body: JSON.stringify(body),
    }),
};
