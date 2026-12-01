"""RCSB PDB connector — experimental structures for a target.

Search API: https://search.rcsb.org/rcsbsearch/v2/query
Data API:   https://data.rcsb.org/rest/v1/core/entry/{id}
Download:   https://files.rcsb.org/download/{id}.pdb | .cif
PDB data is in the public domain (CC0).
"""
from __future__ import annotations

from pydantic import BaseModel

from app.connectors.base import ConnectorError, http_get, http_post_json, provenance
from app.schemas.common import Provenance

SEARCH_URL = "https://search.rcsb.org/rcsbsearch/v2/query"
DATA_ENTRY = "https://data.rcsb.org/rest/v1/core/entry"
NONPOLY_ENTITY = "https://data.rcsb.org/rest/v1/core/nonpolymer_entity"
FILES = "https://files.rcsb.org/download"
LICENSE = "CC0-1.0"

# Non-interesting heteroatoms to ignore when flagging "has drug-like ligand".
_IGNORE_LIGANDS = {"HOH", "DOD", "SO4", "PO4", "GOL", "EDO", "NA", "CL", "K",
                   "MG", "ZN", "CA", "MN", "ACT", "DMS", "PEG", "IOD", "FMT"}


class PDBStructure(BaseModel):
    pdb_id: str
    title: str | None = None
    resolution: float | None = None
    method: str | None = None
    ligands: list[str] = []
    has_ligand: bool = False
    download_url: str
    provenance: Provenance


def search_by_uniprot(uniprot_id: str, limit: int = 25) -> list[str]:
    """Return PDB IDs that map to a UniProt accession (experimental only)."""
    query = {
        "query": {
            "type": "terminal",
            "service": "text",
            "parameters": {
                "attribute": "rcsb_polymer_entity_container_identifiers."
                "reference_sequence_identifiers.database_accession",
                "operator": "exact_match",
                "value": uniprot_id,
            },
        },
        "return_type": "entry",
        "request_options": {
            "paginate": {"start": 0, "rows": limit},
            "results_content_type": ["experimental"],
            "sort": [{"sort_by": "rcsb_entry_info.resolution_combined", "direction": "asc"}],
        },
    }
    try:
        r = http_post_json(SEARCH_URL, query)
    except Exception as exc:  # noqa: BLE001
        raise ConnectorError(f"RCSB search failed for {uniprot_id}: {exc}") from exc
    if r.status_code == 204 or not r.content:
        return []
    return [hit["identifier"] for hit in r.json().get("result_set", [])]


def fetch_entry(pdb_id: str) -> PDBStructure:
    """Fetch resolution/title/method/ligands for one PDB entry."""
    pdb_id = pdb_id.upper()
    r = http_get(f"{DATA_ENTRY}/{pdb_id}")
    data = r.json()

    info = data.get("rcsb_entry_info", {})
    res_list = info.get("resolution_combined") or []
    resolution = res_list[0] if res_list else None
    method = None
    methods = data.get("exptl") or []
    if methods:
        method = methods[0].get("method")
    title = (data.get("struct") or {}).get("title")

    # Resolve bound ligand component IDs via the nonpolymer entities.
    cid = data.get("rcsb_entry_container_identifiers", {})
    ligands: list[str] = []
    for eid in cid.get("non_polymer_entity_ids") or []:
        try:
            ne = http_get(f"{NONPOLY_ENTITY}/{pdb_id}/{eid}").json()
            comp_id = (ne.get("pdbx_entity_nonpoly") or {}).get("comp_id")
            if comp_id and comp_id not in _IGNORE_LIGANDS and comp_id not in ligands:
                ligands.append(comp_id)
        except Exception:  # noqa: BLE001
            continue

    return PDBStructure(
        pdb_id=pdb_id,
        title=title,
        resolution=resolution,
        method=method,
        ligands=ligands,
        has_ligand=bool(ligands),
        download_url=f"{FILES}/{pdb_id}.pdb",
        provenance=provenance("rcsb", f"{DATA_ENTRY}/{pdb_id}", LICENSE, pdb_id),
    )


def best_structures(uniprot_id: str, limit: int = 10) -> list[PDBStructure]:
    """Resolve + enrich the best structures for a target (ligand-bound first)."""
    ids = search_by_uniprot(uniprot_id, limit=limit * 2)
    out: list[PDBStructure] = []
    for pid in ids[: limit * 2]:
        try:
            out.append(fetch_entry(pid))
        except Exception:  # noqa: BLE001
            continue
        if len(out) >= limit * 2:
            break
    # Prefer ligand-bound, then best resolution.
    out.sort(key=lambda s: (not s.has_ligand, s.resolution if s.resolution is not None else 99))
    return out[:limit]


def uniprot_for_pdb(pdb_id: str) -> str | None:
    """Best-effort UniProt accession for a PDB entry (first polymer entity)."""
    pdb_id = pdb_id.upper()
    try:
        entry = http_get(f"{DATA_ENTRY}/{pdb_id}").json()
    except Exception:  # noqa: BLE001
        return None
    poly_ids = (entry.get("rcsb_entry_container_identifiers") or {}).get(
        "polymer_entity_ids"
    ) or []
    for eid in poly_ids:
        try:
            pe = http_get(
                f"https://data.rcsb.org/rest/v1/core/polymer_entity/{pdb_id}/{eid}"
            ).json()
        except Exception:  # noqa: BLE001
            continue
        for ref in (pe.get("rcsb_polymer_entity_container_identifiers") or {}).get(
            "reference_sequence_identifiers", []
        ) or []:
            if ref.get("database_name") == "UniProt":
                return ref.get("database_accession")
    return None


def download_structure(pdb_id: str, fmt: str = "pdb") -> bytes:
    """Download raw coordinates (pdb|cif)."""
    pdb_id = pdb_id.upper()
    r = http_get(f"{FILES}/{pdb_id}.{fmt}")
    return r.content
