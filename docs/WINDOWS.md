# Running OpenForge-CADD on Windows

OpenForge-CADD is Linux-first. The **web GUI is OS-agnostic** (it runs in your
normal Windows browser), but the scientific backend depends on tools that are
Linux/macOS-first — most notably the **AutoDock Vina 1.2 / Meeko** docking stack
and the `make` + `micromamba run` orchestration, which assume a POSIX shell.

The supported way to run everything on a Windows machine is **WSL2** (Windows
Subsystem for Linux). Inside WSL2 the entire stack runs unchanged, and you still
open the GUI in your Windows browser.

> **Native Windows (no WSL)** is *not* supported today: the conda-forge `vina`
> package and Meeko do not ship reliable `win-64` builds, and the Makefile is a
> bash script. Porting would mean repackaging the docking binary and rewriting
> orchestration as a cross-platform task runner — untested, so don't rely on it.

---

## 1. Install WSL2 (one-time)

In an **Administrator PowerShell**:

```powershell
wsl --install -d Ubuntu-22.04
```

Reboot if prompted, then launch **Ubuntu** from the Start menu and create your
Linux username/password. Everything below runs **inside the Ubuntu shell**.

Recommended: install **Docker Desktop for Windows** and enable
*Settings → Resources → WSL Integration → Ubuntu-22.04*. This gives you
Postgres + Redis inside WSL with no extra setup.

## 2. Install the toolchain (inside WSL/Ubuntu)

```bash
sudo apt-get update && sudo apt-get install -y git curl make build-essential

# micromamba
curl -Ls https://micro.mamba.pm/api/micromamba/linux-64/latest \
  | tar -xvj -C "$HOME/.local" bin/micromamba
export PATH="$HOME/.local/bin:$PATH"
echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.bashrc

# Node 20+ (for the GUI) — e.g. via nvm
curl -o- https://raw.githubusercontent.com/nvm-sh/nvm/v0.40.1/install.sh | bash
. ~/.bashrc && nvm install 20
```

Keep the repo on the **Linux filesystem** (e.g. `~/openforge-cadd`), *not* under
`/mnt/c/...` — the Windows drive mount is much slower and breaks some file locks.

```bash
git clone <your-repo-url> ~/openforge-cadd
cd ~/openforge-cadd
```

## 3. Build and run (identical to Linux)

```bash
export PATH="$HOME/.local/bin:$PATH"
export MAMBA_ROOT_PREFIX="$PWD/.micromamba"

make setup-envs            # solves openforge-api / -dock / -chem / -synth
make download-p2rank       # P2Rank Java release
make download-aizynth-data # retrosynthesis models (optional)

make infra-up && make migrate   # Postgres + Redis via Docker Desktop
make seed                        # ABL1 demo data

# run each in its own WSL terminal:
make api            # FastAPI   -> http://localhost:8000/docs
make worker-dock    # docking/prep worker
make worker-chem    # cheminformatics/ADMET worker
make frontend       # Vite GUI  -> http://localhost:5173
```

## 4. Open the GUI from Windows

WSL2 forwards `localhost`, so just open **http://localhost:5173** in any Windows
browser (Edge, Chrome, Firefox). The 3D viewer (Mol\*) and charts (Plotly) load
normally.

## 5. Verify it works

```bash
make benchmark-abl1
```

Expected (CPU, ~1 min): ABL1 / 1IEP Imatinib redock **RMSD < 2.0 Å**, the
**Met318 hinge H-bond** via ProLIF, and ADMET-AI scoring — the same result as on
native Linux.

---

## Troubleshooting

| Symptom | Fix |
|---|---|
| `micromamba: command not found` | `export PATH="$HOME/.local/bin:$PATH"` (add to `~/.bashrc`). |
| `make infra-up` can't reach Docker | Enable Docker Desktop's WSL integration for your distro. |
| Slow installs / file-lock errors | Move the repo off `/mnt/c` onto the native Linux filesystem (`~/`). |
| `localhost:5173` won't open from Windows | Ensure you're on WSL2 (`wsl -l -v` shows VERSION 2), then restart the Vite server. |
| GPU Phase-2 tools (Boltz-2, Uni-Dock, …) | Require an extended GPU worker; Phase-1 (this doc) is CPU-only and complete. |
