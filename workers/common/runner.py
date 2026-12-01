"""Generic adapter CLI entrypoint — the bridge between envs.

Invoked as::

    python -m workers.common.runner <module:ClassName> <input.json> <workdir> <output.json>

Reads a JSON input, runs the adapter's full validated lifecycle, and writes the
ToolResult JSON to ``output.json``. This is how the API (openforge-api env)
drives a tool that must run in another env (openforge-dock / -chem / -synth):
it shells out via ``micromamba run -n <env> python -m workers.common.runner``.

Keeping it a thin, dependency-light shim means every worker env only needs
``pydantic`` + the tool's own libraries — not the whole backend.
"""
from __future__ import annotations

import importlib
import json
import sys
from pathlib import Path

# Make `workers` and `app` importable regardless of CWD.
_REPO = Path(__file__).resolve().parents[2]
for p in (_REPO, _REPO / "backend"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))


def _load_adapter(spec: str):
    module_name, _, cls_name = spec.partition(":")
    if not cls_name:
        raise SystemExit(f"adapter spec must be 'module:ClassName', got {spec!r}")
    module = importlib.import_module(module_name)
    return getattr(module, cls_name)


def main(argv: list[str]) -> int:
    if len(argv) != 4:
        print(__doc__)
        return 2
    spec, input_path, workdir, output_path = argv
    adapter_cls = _load_adapter(spec)

    raw = json.loads(Path(input_path).read_text())
    result = adapter_cls().run(raw, workdir)
    Path(output_path).write_text(json.dumps(result))
    # Echo status to stderr for live logs; stdout stays clean for the JSON file.
    print(f"[runner] {spec} -> {result.get('status')}", file=sys.stderr)
    return 0 if result.get("status") != "failed" else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
