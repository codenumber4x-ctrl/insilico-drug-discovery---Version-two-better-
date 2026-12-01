# GUI end-to-end smoke test

Headless Playwright check that the GUI actually renders and talks to the backend:
verifies the health badge is online, all 4 tabs render, the seeded molecules
appear in Hit Triage (with 2D depictions + MPO), the Help modal opens, and that
the Mol* 3D viewport loads a real structure (1IEP) from RCSB. Screenshots are
written to `/tmp/openforge-shots/`.

## Run

```bash
# 1. start the stack (zero-dependency):
make dev-all          # in one terminal

# 2. in another terminal:
npx playwright install chromium      # first time only
node tests/e2e/gui_smoke.cjs         # uses http://127.0.0.1:5173 by default
BASE_URL=http://127.0.0.1:5173 node tests/e2e/gui_smoke.cjs
```

Exits non-zero if the health badge is offline or any tab fails to render.
Verified result: 4 tabs, 4 seeded molecules in triage, Help opens, 1IEP loads in 3D.
