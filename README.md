# OpenForge-CADD

**Modular, open-source, license-safe Automated Drug Discovery Platform &
Interactive Web Workbench.** Runs on a single Linux laptop (CPU) today; cleanly
extensible to GPU/HPC later.

> Status: under active construction. See [`PROGRESS.md`](./PROGRESS.md) for the
> live build checkpoint and resume guide.

## Architecture at a glance

- **Backend / API:** Python 3.11, FastAPI + Pydantic v2 + SQLAlchemy 2.0, Celery.
- **Scientific workers:** isolated **Micromamba** envs (`openforge-api`,
  `openforge-dock`, `openforge-chem`, `openforge-synth`) communicating via JSON
  schemas + files on disk — no shared monster env, no version conflicts.
- **Frontend:** TypeScript + React 18 + Vite + Tailwind + shadcn/ui, with
  Mol* (3D), Ketcher (2D), TanStack Table, Plotly.js, React Flow.
- **Infra (laptop):** Docker Compose runs **only** Postgres 16 + Redis 7.
  API, workers, and Vite run natively for instant hot-reload.

## License posture (core = MIT / BSD / Apache-2.0 / LGPL only)

RDKit · PDBFixer · OpenMM · P2Rank · AutoDock Vina 1.2 · Meeko · ProLIF ·
MDAnalysis · Chemprop v2 · ADMET-AI · AiZynthFinder · Mol* · Ketcher.
**Forbidden in core:** GPL/AGPL tools (gnina, PLIP, AutoDock-GPU, AmberTools)
and non-commercial weights (AlphaFold 3).

## Quick start

```bash
# 0. install micromamba (if absent) — see PROGRESS.md
export PATH="$HOME/.local/bin:$PATH"

# 1. create isolated scientific envs (api -> chem -> dock -> synth)
make setup-envs

# 2. external binaries + data
make download-p2rank
make download-aizynth-data

# 3. start infra (Postgres + Redis)
make infra-up && make migrate

# 4. run the stack
make api            # http://localhost:8000  (docs at /docs)
make worker-dock    # docking/prep worker
make worker-chem    # cheminformatics/ADMET worker
make frontend       # http://localhost:5173

# verify end-to-end on a laptop:
make benchmark-abl1 # ABL1 / 1IEP / Imatinib redock (RMSD < 2.0 Å) + ProLIF + ADMET-AI
```

## Windows

The GUI runs in any Windows browser, but the docking backend is Linux-first.
Run the whole stack on Windows via **WSL2** — step-by-step guide:
[`docs/WINDOWS.md`](./docs/WINDOWS.md).

## Phase plan

- **Phase 1 (now, CPU laptop):** connectors, RDKit, PDBFixer, P2Rank, Meeko,
  Vina 1.2, ProLIF, ADMET-AI, Chemprop v2, AiZynthFinder.
- **Phase 2 (pluggable, GPU/extended):** Boltz-2, Uni-Dock, REINVENT 4,
  OpenMM long MD, OpenFE — wired as typed `BaseToolAdapter` plugins + UI toggles.
