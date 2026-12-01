"""Live connector/resolution integration tests.

Skipped unless OPENFORGE_RUN_NETWORK_TESTS=1 (they hit external APIs).
Run with: OPENFORGE_RUN_NETWORK_TESTS=1 pytest tests/integration -v
"""
from __future__ import annotations

import os

import pytest

pytestmark = pytest.mark.skipif(
    os.getenv("OPENFORGE_RUN_NETWORK_TESTS") != "1",
    reason="network tests disabled (set OPENFORGE_RUN_NETWORK_TESTS=1)",
)


def test_resolve_abl1(client):
    pid = client.post("/projects", json={"name": "ABL1 live"}).json()["id"]
    r = client.post(f"/projects/{pid}/targets?resolve=true", json={"uniprot_id": "P00519"})
    assert r.status_code == 201
    tgt = r.json()
    assert tgt["gene_symbol"] == "ABL1"
    assert tgt["annotations"]["is_kinase"] is True
    # Open Targets enrichment persisted (JSON mutation tracked).
    diseases = tgt["annotations"].get("opentargets", {}).get("diseases", [])
    assert len(diseases) > 0

    tid = tgt["id"]
    structs = client.get(f"/projects/{pid}/targets/{tid}/structures").json()
    assert len(structs) >= 2
    assert any(s["source"] == "alphafold" for s in structs)
    assert any(s["source"] == "rcsb" and s["has_ligand"] for s in structs)
