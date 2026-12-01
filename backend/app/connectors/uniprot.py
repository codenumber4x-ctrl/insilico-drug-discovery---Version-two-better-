"""UniProt connector — sequence + family/domain annotations.

REST: https://rest.uniprot.org/uniprotkb/{acc}.json
Data license: CC BY 4.0.
"""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel

from app.connectors.base import ConnectorError, http_get, provenance
from app.schemas.common import Provenance

BASE = "https://rest.uniprot.org/uniprotkb"
LICENSE = "CC-BY-4.0"


class UniProtEntry(BaseModel):
    uniprot_id: str
    gene_symbol: str | None = None
    protein_name: str | None = None
    organism: str | None = None
    sequence: str | None = None
    length: int | None = None
    # kinase/GPCR/domain hints extracted from keywords + features
    families: list[str] = []
    is_kinase: bool = False
    is_gpcr: bool = False
    domains: list[dict[str, Any]] = []
    provenance: Provenance


def _primary_gene(data: dict) -> str | None:
    genes = data.get("genes") or []
    if genes and genes[0].get("geneName"):
        return genes[0]["geneName"].get("value")
    return None


def fetch_entry(accession: str) -> UniProtEntry:
    """Fetch a UniProtKB entry by accession (e.g. P00519)."""
    try:
        r = http_get(f"{BASE}/{accession}.json")
    except Exception as exc:  # noqa: BLE001
        raise ConnectorError(f"UniProt fetch failed for {accession}: {exc}") from exc
    data = r.json()

    desc = (data.get("proteinDescription") or {}).get("recommendedName", {})
    protein_name = (desc.get("fullName") or {}).get("value")
    organism = (data.get("organism") or {}).get("scientificName")
    seq = (data.get("sequence") or {}).get("value")

    keywords = [k.get("name", "") for k in data.get("keywords", [])]
    features = data.get("features", [])
    domains = [
        {"type": f.get("type"), "description": f.get("description"),
         "start": (f.get("location", {}).get("start") or {}).get("value"),
         "end": (f.get("location", {}).get("end") or {}).get("value")}
        for f in features
        if f.get("type") in {"Domain", "Active site", "Binding site"}
    ]
    kw_blob = " ".join(keywords).lower()
    name_blob = (protein_name or "").lower()
    search_blob = f"{kw_blob} {name_blob}"
    is_kinase = "kinase" in search_blob or any(
        "kinase" in (d.get("description") or "").lower() for d in domains
    )
    is_gpcr = (
        "coupled receptor" in search_blob
        or "gpcr" in search_blob
        or "adrenergic receptor" in name_blob
    )

    return UniProtEntry(
        uniprot_id=data.get("primaryAccession", accession),
        gene_symbol=_primary_gene(data),
        protein_name=protein_name,
        organism=organism,
        sequence=seq,
        length=(data.get("sequence") or {}).get("length"),
        families=keywords[:15],
        is_kinase=is_kinase,
        is_gpcr=is_gpcr,
        domains=domains[:25],
        provenance=provenance("uniprot", f"{BASE}/{accession}.json", LICENSE, accession),
    )


def search_by_gene(gene: str, organism_id: int = 9606) -> UniProtEntry | None:
    """Resolve a gene symbol to a reviewed (Swiss-Prot) human entry."""
    params = {
        "query": f"gene:{gene} AND organism_id:{organism_id} AND reviewed:true",
        "format": "json",
        "size": 1,
        "fields": "accession",
    }
    r = http_get(f"{BASE}/search", params=params)
    results = r.json().get("results", [])
    if not results:
        return None
    return fetch_entry(results[0]["primaryAccession"])
