"""Milestone-1 API smoke tests: health, project/molecule/target/pipeline CRUD."""
from __future__ import annotations


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["service"] == "openforge-cadd"


def test_tools_registry(client):
    r = client.get("/tools")
    assert r.status_code == 200
    tools = r.json()
    names = {t["name"] for t in tools}
    # Phase-1 laptop tools present.
    assert {"rdkit_standardize", "pdbfixer", "p2rank", "vina", "prolif",
            "admet_ai", "chemprop", "aizynthfinder"} <= names
    # Phase-2 pluggable, disabled + GPU-flagged.
    boltz = next(t for t in tools if t["name"] == "boltz2")
    assert boltz["phase"] == "phase2" and boltz["requires_gpu"] and not boltz["enabled"]


def test_project_molecule_flow(client):
    # create project
    r = client.post("/projects", json={"name": "ABL1 campaign"})
    assert r.status_code == 201
    pid = r.json()["id"]

    # add aspirin + ibuprofen
    r = client.post(
        f"/projects/{pid}/molecules",
        json={"smiles": "CC(=O)Oc1ccccc1C(=O)O", "name": "aspirin"},
    )
    assert r.status_code == 201
    mol = r.json()
    assert mol["inchikey"] == "BSYNRYMUTXBXSQ-UHFFFAOYSA-N"
    assert mol["descriptors"]["lipinski_pass"] is True

    # dedup: same molecule returns same id
    r2 = client.post(
        f"/projects/{pid}/molecules",
        json={"smiles": "O=C(O)c1ccccc1OC(C)=O"},  # aspirin, different writing
    )
    assert r2.json()["id"] == mol["id"]

    # batch, one invalid skipped
    r = client.post(
        f"/projects/{pid}/molecules/batch",
        json={"smiles_list": ["CCO", "not_a_smiles", "c1ccccc1"]},
    )
    assert r.status_code == 201
    assert len(r.json()) == 2

    # list
    r = client.get(f"/projects/{pid}/molecules")
    assert r.status_code == 200
    assert len(r.json()) == 3  # aspirin + ethanol + benzene

    # svg artifact served
    r = client.get(f"/projects/{pid}/molecules/{mol['id']}/svg")
    assert r.status_code == 200
    assert "svg" in r.headers["content-type"]
    assert r.text.strip().startswith("<?xml") or "<svg" in r.text


def test_target_and_pipeline(client):
    pid = client.post("/projects", json={"name": "p"}).json()["id"]

    # resolve=false keeps the unit test offline + deterministic (no connectors).
    r = client.post(
        f"/projects/{pid}/targets?resolve=false",
        json={"gene_symbol": "ABL1", "pdb_id": "1IEP"},
    )
    assert r.status_code == 201
    assert r.json()["annotations"]["seed_pdb_id"] == "1IEP"

    # target requires at least one identifier
    r = client.post(f"/projects/{pid}/targets?resolve=false", json={})
    assert r.status_code == 422

    # pipeline run + gate decision
    r = client.post(f"/projects/{pid}/pipelines", json={"name": "VS", "dag": {"nodes": [], "edges": []}})
    assert r.status_code == 201
    rid = r.json()["id"]

    r = client.post(
        f"/projects/{pid}/pipelines/{rid}/gate",
        json={"node_id": "gate1", "approved_molecule_ids": ["m1"], "rejected_molecule_ids": []},
    )
    assert r.status_code == 200
    assert r.json()["state"]["gates"]["gate1"]["status"] == "approved"
