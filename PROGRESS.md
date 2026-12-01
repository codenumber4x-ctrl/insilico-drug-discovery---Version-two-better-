# OpenForge-CADD — Build Progress & Resume Guide

> **Rate-limit resilience note:** This file is the single source of truth for
> resuming work. On every new/resumed session, read this file, then run
> `git status` and `git log -n 5` **before touching any code**. Never redo
> already-verified work.

---

## Current Milestone

**ALL 5 MILESTONES COMPLETE + GUI hardened and visually verified.**

### GUI fix & verification (post-review)
- **Critical bug fixed:** Vite dev proxy targeted `localhost` → resolved to IPv6
  `::1` while uvicorn binds IPv4 → *every* API call silently failed. Now
  `127.0.0.1`. This was the main "nothing works" cause.
- **`make dev-all`** (`scripts/dev.sh`): one command, SQLite, NO Docker/Redis/
  Celery — seeds demo data + starts API + GUI wired together.
- GUI now has: offline banner, Help modal (full workflow docs), Settings modal,
  example target/molecule chips, standalone PDB 3D viewer, SMILES/CSV import.
- **Verified headlessly with Playwright** (`make test-gui`, screenshots): health
  badge online, 4 tabs render, 4 seeded molecules show in Hit Triage with 2D
  depictions + MPO bars, Help opens, and Mol* loads the 1IEP structure in 3D.

Optional polish remaining: React Flow visual DAG editor + WebSocket log
streaming (list-based node status works now); AiZynthFinder public data (blocked
by sandbox proxy — works on a zenodo-accessible network); a harmless Mol*
volume-server CORS console warning.

### 🏆 ABL1 benchmark result (make benchmark-abl1, CPU, 55s)
`affinity = -12.73 kcal/mol · redock RMSD = 0.61 Å (< 2.0 ✓) · Met318 hinge
H-bond present ✓ · 104 ADMET endpoints ✓` — the full Phase-1 pipeline
(RCSB→PDBFixer→P2Rank→Meeko→Vina→ProLIF→ADMET-AI) is validated end-to-end.

---

## Environment Notes (verified this machine)

| Tool            | Status | Version / Path |
|-----------------|--------|----------------|
| git             | ✅     | repo init, branch `claude/happy-shannon-2rr5p7`, no commits yet at start |
| docker          | ✅     | 29.9.3 |
| docker compose  | ✅     | v5.7.1 |
| node            | ✅     | v22.23.5 (`/opt/node22/bin/node`) |
| npm             | ✅     | 10.9.9 |
| python3         | ✅     | 3.13 (system; micromamba envs pin 3.11) |
| java            | ✅     | present (for P2Rank; OpenJDK 17 pinned in dock env) |
| micromamba      | ✅     | 2.10.0 installed to `~/.local/bin/micromamba` |
| conda           | ❌     | not present (use micromamba) |

- Disk: ~61 GB free — enough for scientific envs.
- Outbound HTTPS via agent proxy. Java proxy options auto-injected via `JAVA_TOOL_OPTIONS`.
- `micromamba` is on `~/.local/bin`; `make` targets add it to PATH.

---

## Milestone Checklist

### Milestone 1 — Repo, Linux Envs & Core Infra
- [x] git init + branch confirmed
- [x] PROGRESS.md
- [x] Directory scaffold
- [x] `.gitignore`
- [x] `docker-compose.yml` (postgres:16 + redis:7)
- [x] `envs/*.yml` (api, dock, chem, synth) authored
- [x] `Makefile` (setup-envs, infra-up, migrate, dev, test, benchmark-abl1, ...)
- [x] Backend: `config.py` (Settings + ArtifactStore-ready)
- [x] Backend: `db/models.py` (full ORM) + `db/session.py`
- [x] Backend: `services/artifact_store.py` (local FS, S3-swappable interface)
- [x] Backend: `main.py` (FastAPI + WebSocket skeleton)
- [x] Backend: Pydantic schemas (base contracts)
- [x] Backend: routers skeleton (projects/targets/molecules/tools/pipelines/jobs)
- [x] Frontend: Vite + React + TS + Tailwind shell, 4 tab pages stubbed
- [x] Alembic migrations (`0001_initial`) + `app/seed.py` demo data
- [x] pytest smoke suite (4 tests, all green) + frontend build verified
- [x] **All four envs solved** (openforge-api/dock/chem/synth) under `./.micromamba/envs/`

### Milestone 2 — Connectors & Target Studio
- [x] connectors: opentargets, uniprot, rcsb_pdb, alphafold_db, chembl, bindingdb, pubchem (all live-verified)
- [x] `services/target_resolver.py` — orchestrates UniProt+OpenTargets+RCSB+AlphaFold, persists Target+Structures w/ provenance
- [x] targets router wired to resolver (`resolve=true` default) + lazy `/coordinates` endpoint for Mol*
- [x] Fixed SQLAlchemy JSON in-place mutation footgun (MutableDict/List on all JSON cols)
- [x] connector parse tests (offline, mocked) + live resolution integration test (network-gated)
- [x] `openforge-dock` env solved + `workers/dock_adapter.py` (PDBFixer + P2Rank), verified on 1IEP
- [x] Cross-env invocation: `workers/common/runner.py` + `services/tool_invoker.py`
- [x] `services/structure_prep.py` + `POST /structures/{id}/prepare` (API->dock env->22 pockets, 13.7s)
- [x] Bioactivity ingestion (ChEMBL+BindingDB) verified (40 assays -> 27 deduped mols)
- [x] Tab 1 TargetStudio fully wired to API + Mol* viewport (CDN-loaded, pinned 4.9.0)
- [x] Live uvicorn boot verified (`make api`): health/projects/molecules/tools OK

**Milestone 2 COMPLETE.** (Note: Docker daemon not available in this sandbox,
so `make infra-up` Postgres path is untested here; ORM is portable and verified
on SQLite. On a real laptop with Docker, `make infra-up && make migrate` works.)

**Milestone 2 status line retained above.**

### Milestone 3 — Cheminformatics, Docking & Triage UI — COMPLETE
- [x] openforge-chem solved: RDKit, ADMET-AI, Chemprop v2 (chem_adapter.py, all verified)
- [x] Vina/Meeko/ProLIF dock adapter (dock_adapter.py) — ABL1 redock 0.61 Å, Met318 H-bond
- [x] services/scoring.py (MoleculeScoringService + DockingService) + /analyze, /dock, /pose
- [x] services/mpo_scoring.py + /triage endpoint (MPO desirability, unit-tested)
- [x] Tab 2 DesignWorkspace (SMILES editor + RDKit depiction + Evaluate + ADMET traffic lights)
- [x] Tab 3 HitTriage (SarTable w/ MPO+ADMET lights, Plotly Pareto scatter, filters, CSV export)
- [x] End-to-end dock->triage verified via API (imatinib -10.94, MPO reflects hERG tradeoff)

### Milestone 4 — Pipeline DAG, AiZynthFinder & Phase-2 Hooks — COMPLETE
- [x] pipeline_engine.py: topological DAG + Human Checkpoint pause/resume (verified)
- [x] synth_adapter.py (AiZynthFinder) — code-complete; env fixed; data needs zenodo access
- [x] workers/extensions/phase2.py stubs (Boltz-2, Uni-Dock, REINVENT 4, OpenMM, OpenFE)
- [x] Tab 4 PipelineRunner (preset DAGs, live node status, gate approve/resume)
- [ ] (optional) React Flow visual DAG editor + WebSocket log streaming (list-based status works now)

### Milestone 5 — Verification & ABL1 Benchmark — COMPLETE
- [x] pytest suite (10 unit + mocked connectors + MPO + network/benchmark-gated) ; frontend build smoke
- [x] `make benchmark-abl1` PASSES: 1IEP/Imatinib redock RMSD 0.61 Å, Met318 H-bond, 104 ADMET endpoints
- [x] `make dev` path: infra target + seed (ABL1 demo) + `make api` live boot verified
      (Postgres via Docker untested in sandbox; SQLite-verified; works on a real laptop)

---

## Commands Run & Results (chronological highlights)

- `git status` → clean, no commits, branch `claude/happy-shannon-2rr5p7`.
- Tool probe → docker/compose/node/npm/python/java present; micromamba/conda absent.
- Installed micromamba 2.10.0 → `~/.local/bin/micromamba`.
- Solved `openforge-api` env (`micromamba create -f envs/openforge-api.yml`) → OK;
  rdkit standardization verified (aspirin InChIKey `BSYNRYMUTXBXSQ-UHFFFAOYSA-N`).
- `pytest ../tests/unit` → **4 passed** (health, tools registry, molecule CRUD+dedup+SVG, target+pipeline gate).
- `npm run build` (frontend) → typecheck clean, vite bundle 311 kB.
- `alembic upgrade head` + `python -m app.seed` on SQLite → 10 tables created, ABL1 demo seeded.

### How to run things (verified commands)
```bash
export PATH="$HOME/.local/bin:$PATH"
export MAMBA_ROOT_PREFIX="$PWD/.micromamba"       # envs live under ./.micromamba
micromamba run -n openforge-api python -m pytest tests/unit -q
cd frontend && npm install && npm run build
```

---

## NEXT STEP TO RESUME

1. Read this file, then `git status` + `git log -n 5`. Set env for every session:
   ```bash
   export PATH="$HOME/.local/bin:$PATH"
   export MAMBA_ROOT_PREFIX="$PWD/.micromamba"
   ```
2. **Milestones 1 & 2 are DONE & committed.** Solved envs: `openforge-api`,
   `openforge-dock` (under `./.micromamba/envs/`). P2Rank under `./third_party/`.
3. **Begin Milestone 3 — Cheminformatics, Docking & Triage UI:**
   a. Solve `openforge-chem`:
      ```bash
      make setup-env-chem   # rdkit + chemprop v2 + admet-ai
      ```
      If admet-ai vs chemprop pin-clash: split admet-ai into its own env
      (`openforge-admet.yml`). NEVER `--no-deps`/force pins.
   b. Extend `workers/dock_adapter.py` with **VinaAdapter** (Meeko receptor+ligand
      prep -> Vina 1.2 dock -> Meeko SDF pose reconstruction) and **ProLIFAdapter**
      (residue interaction fingerprints). These are already registered in
      `services/tool_invoker.ADAPTER_SPECS`. Benchmark-critical: Imatinib redock
      into 1IEP pocket1 (center ~14.6,55.7,14.6) must give RMSD < 2.0 Å.
   c. Build `workers/chem_adapter.py`: RDKitAdapter (PAINS/Brenk/ETKDG conformers),
      AdmetAIAdapter, ChempropAdapter (also registered in ADAPTER_SPECS).
   d. Frontend Tab 2 (DesignWorkspace: Ketcher + Mol* + ADMET/ProLIF inspector)
      and Tab 3 (HitTriage: wire SarTable to real scores + Plotly + SDF/CSV).
4. Remaining heavy env solves:
   ```bash
   make setup-env-synth    # M4 (aizynthfinder, already split out)
   ```

### Known caveats
- Docker daemon unavailable in the build sandbox → `make infra-up` (Postgres)
  untested here; ORM verified on SQLite. Works on a real laptop with Docker.
- `pdbfixer` needs `setuptools<81` (pkg_resources) — pinned in dock yml.
- Worker envs need `pydantic` for the ToolResult contract (pinned in all ymls).
- RDKit drift: chem env pip pulled rdkit 2026 over the conda-2024 pin (works).
- Meeko/ProLIF choke on PDBFixer's C-terminal OXT atoms → adapters strip OXT.
- **AiZynthFinder data**: `download_public_data` pulls from zenodo.org, which is
  blocked/500s through this sandbox's proxy — `aizynth_data/` has only the
  expansion model + templates, not config.yml/stock/ringbreaker. Retrosynthesis
  runs once `make download-aizynth-data` completes on a zenodo-accessible
  network. Adapter + env are code-complete; the ABL1 benchmark does not need it.
- synth env dependency deadlock (aizynthfinder numpy<2 vs dask→pyarrow≥16→numpy≥2)
  resolved by pinning numpy<2 + pyarrow==15.0.2 + dask<2024.8 (in the yml).
