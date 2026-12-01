"""Offline connector parsing tests (HTTP mocked). No network required."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))


class FakeResp:
    def __init__(self, payload, content=b"", status=200):
        self._payload = payload
        self.content = content or b"x"
        self.status_code = status
        self.headers = {"content-type": "application/json"}

    def json(self):
        return self._payload


def test_bindingdb_affinity_parsing():
    from app.connectors.bindingdb import _parse_affinity

    assert _parse_affinity("<1.000") == ("<", 1.0)
    assert _parse_affinity(">10000") == (">", 10000.0)
    assert _parse_affinity("50") == ("=", 50.0)
    assert _parse_affinity(None) == (None, None)
    assert _parse_affinity("n/a") == (None, None)


def test_uniprot_parse_kinase(monkeypatch):
    from app.connectors import uniprot

    payload = {
        "primaryAccession": "P00519",
        "genes": [{"geneName": {"value": "ABL1"}}],
        "proteinDescription": {"recommendedName": {"fullName": {"value": "Tyrosine-protein kinase ABL1"}}},
        "organism": {"scientificName": "Homo sapiens"},
        "sequence": {"value": "MLEICLK", "length": 1130},
        "keywords": [{"name": "Kinase"}, {"name": "Transferase"}],
        "features": [{"type": "Domain", "description": "Protein kinase",
                      "location": {"start": {"value": 242}, "end": {"value": 492}}}],
    }
    monkeypatch.setattr(uniprot, "http_get", lambda *a, **k: FakeResp(payload))
    e = uniprot.fetch_entry("P00519")
    assert e.gene_symbol == "ABL1"
    assert e.is_kinase is True
    assert e.length == 1130
    assert e.provenance.license == "CC-BY-4.0"


def test_rcsb_ligand_parsing(monkeypatch):
    from app.connectors import rcsb_pdb

    entry = {
        "rcsb_entry_info": {"resolution_combined": [2.1]},
        "exptl": [{"method": "X-RAY DIFFRACTION"}],
        "struct": {"title": "C-ABL KINASE DOMAIN"},
        "rcsb_entry_container_identifiers": {"non_polymer_entity_ids": ["2", "3"]},
    }
    nonpoly = {
        "2": {"pdbx_entity_nonpoly": {"comp_id": "CL", "name": "CHLORIDE ION"}},
        "3": {"pdbx_entity_nonpoly": {"comp_id": "STI", "name": "IMATINIB"}},
    }

    def fake_get(url, *a, **k):
        if "nonpolymer_entity" in url:
            eid = url.rstrip("/").split("/")[-1]
            return FakeResp(nonpoly[eid])
        return FakeResp(entry)

    monkeypatch.setattr(rcsb_pdb, "http_get", fake_get)
    s = rcsb_pdb.fetch_entry("1IEP")
    assert s.resolution == 2.1
    assert "STI" in s.ligands      # Imatinib kept
    assert "CL" not in s.ligands   # chloride ignored
    assert s.has_ligand is True
