# OpenForge-CADD — Build Progress & Resume Guide

> **Rate-limit resilience note:** This file is the single source of truth for
> resuming work. On every new/resumed session, read this file, then run
> `git status` and `git log -n 5` **before touching any code**. Never redo
> already-verified work.

---

## Current Milestone

**Milestone 1 — Repo, Linux Envs & Core Infra** (in progress)

### Active sub-task
Scaffolding backend FastAPI skeleton + SQLAlchemy models + ArtifactStore and
React/Vite shell. Micromamba env YAMLs authored but **not yet solved** (heavy
scientific solves deferred — see NEXT STEP TO RESUME).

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
- [ ] **Solve micromamba envs** (deferred — heavy; see NEXT STEP)

### Milestone 2 — Connectors & Target Studio
- [ ] connectors: opentargets, uniprot, rcsb_pdb, alphafold_db, chembl, bindingdb, pubchem
- [ ] openforge-dock: PDBFixer + P2Rank adapters
- [ ] Tab 1 TargetStudio with Mol*

### Milestone 3 — Cheminformatics, Docking & Triage UI
- [ ] openforge-chem: RDKit, ADMET-AI, Chemprop v2
- [ ] Vina/Meeko/ProLIF dock adapter
- [ ] Tab 2 DesignWorkspace (Ketcher + Mol* + Inspector)
- [ ] Tab 3 HitTriage (table + Plotly + SDF/CSV)

### Milestone 4 — Pipeline DAG, AiZynthFinder & Phase-2 Hooks
- [ ] pipeline_engine.py with Human Checkpoints
- [ ] synth_adapter.py (AiZynthFinder)
- [ ] workers/extensions stubs (Boltz-2, Uni-Dock, REINVENT 4, OpenMM, OpenFE)
- [ ] Tab 4 PipelineRunner (React Flow + WebSocket logs)

### Milestone 5 — Verification & ABL1 Benchmark
- [ ] pytest suite + frontend build/smoke
- [ ] `make benchmark-abl1` (ABL1 / 1IEP / Imatinib redock RMSD < 2.0 Å, Met318 H-bond, ADMET-AI)
- [ ] `make dev` full stack + seeded demo data

---

## Commands Run & Results (chronological highlights)

- `git status` → clean, no commits, branch `claude/happy-shannon-2rr5p7`.
- Tool probe → docker/compose/node/npm/python/java present; micromamba/conda absent.
- Installed micromamba 2.10.0 → `~/.local/bin/micromamba`.

---

## NEXT STEP TO RESUME

1. Read this file, then `git status` + `git log -n 5`.
2. If backend scaffold committed: proceed to **solve the micromamba envs**:
   ```bash
   export PATH="$HOME/.local/bin:$PATH"
   make setup-env-api      # lightest first (rdkit + fastapi stack)
   ```
   Solve order: api → chem → dock → synth. If `openforge-chem`
   (admet-ai + chemprop) conflicts, that is expected — `aizynthfinder` is
   already split into `openforge-synth.yml`; if admet-ai vs chemprop still
   clash, split admet-ai into its own env. **Never** use `--no-deps` or force
   broken pins.
3. Then begin **Milestone 2** connectors (start with `uniprot.py` — simplest REST).
