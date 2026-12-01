"""Open Targets connector — disease associations + tractability.

GraphQL: https://api.platform.opentargets.org/api/v4/graphql
Data license: CC0 1.0 (Open Targets Platform).
"""
from __future__ import annotations

from pydantic import BaseModel

from app.connectors.base import ConnectorError, http_post_json, provenance
from app.schemas.common import Provenance

GRAPHQL = "https://api.platform.opentargets.org/api/v4/graphql"
LICENSE = "CC0-1.0"

_SEARCH_Q = """
query Search($q: String!) {
  search(queryString: $q, entityNames: ["target"], page: {index: 0, size: 1}) {
    hits { id name entity object { ... on Target { approvedSymbol biotype } } }
  }
}
"""

_TARGET_Q = """
query Target($id: String!) {
  target(ensemblId: $id) {
    id
    approvedSymbol
    approvedName
    biotype
    tractability { label modality value }
    associatedDiseases(page: {index: 0, size: 10}) {
      count
      rows { score disease { id name } }
    }
  }
}
"""


class DiseaseAssociation(BaseModel):
    disease_id: str
    disease_name: str
    score: float


class OpenTargetsTarget(BaseModel):
    ensembl_id: str
    approved_symbol: str | None = None
    approved_name: str | None = None
    biotype: str | None = None
    tractability: list[dict] = []
    associated_diseases: list[DiseaseAssociation] = []
    provenance: Provenance


def _query(q: str, variables: dict) -> dict:
    try:
        r = http_post_json(GRAPHQL, {"query": q, "variables": variables})
    except Exception as exc:  # noqa: BLE001
        raise ConnectorError(f"Open Targets query failed: {exc}") from exc
    payload = r.json()
    if payload.get("errors"):
        raise ConnectorError(f"Open Targets GraphQL errors: {payload['errors']}")
    return payload.get("data", {})


def search_target(symbol: str) -> str | None:
    """Resolve a gene symbol to an Ensembl gene ID."""
    data = _query(_SEARCH_Q, {"q": symbol})
    hits = (data.get("search") or {}).get("hits") or []
    return hits[0]["id"] if hits else None


def fetch_target(symbol_or_ensembl: str) -> OpenTargetsTarget | None:
    """Fetch tractability + top disease associations for a target."""
    ensembl = (
        symbol_or_ensembl
        if symbol_or_ensembl.startswith("ENSG")
        else search_target(symbol_or_ensembl)
    )
    if not ensembl:
        return None

    data = _query(_TARGET_Q, {"id": ensembl})
    t = data.get("target")
    if not t:
        return None

    assoc = (t.get("associatedDiseases") or {}).get("rows") or []
    diseases = [
        DiseaseAssociation(
            disease_id=row["disease"]["id"],
            disease_name=row["disease"]["name"],
            score=row["score"],
        )
        for row in assoc
    ]
    return OpenTargetsTarget(
        ensembl_id=t["id"],
        approved_symbol=t.get("approvedSymbol"),
        approved_name=t.get("approvedName"),
        biotype=t.get("biotype"),
        tractability=t.get("tractability") or [],
        associated_diseases=diseases,
        provenance=provenance("opentargets", GRAPHQL, LICENSE, ensembl),
    )
