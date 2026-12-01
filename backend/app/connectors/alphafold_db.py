"""AlphaFold DB connector — predicted structure fallback + confidence.

REST: https://alphafold.ebi.ac.uk/api/prediction/{uniprot}
Data license: CC BY 4.0. (Note: AlphaFold *3* weights are non-commercial and are
NOT used; AlphaFold DB predicted coordinates under CC BY 4.0 are fine.)
"""
from __future__ import annotations

from pydantic import BaseModel

from app.connectors.base import ConnectorError, http_get, provenance
from app.schemas.common import Provenance

API = "https://alphafold.ebi.ac.uk/api/prediction"
LICENSE = "CC-BY-4.0"


class AlphaFoldModel(BaseModel):
    uniprot_id: str
    model_version: str | None = None
    pdb_url: str | None = None
    cif_url: str | None = None
    pae_url: str | None = None
    mean_plddt: float | None = None
    provenance: Provenance


def fetch_model(uniprot_id: str) -> AlphaFoldModel | None:
    """Fetch the AlphaFold DB prediction metadata for a UniProt accession."""
    try:
        r = http_get(f"{API}/{uniprot_id}")
    except Exception as exc:  # noqa: BLE001
        raise ConnectorError(f"AlphaFold fetch failed for {uniprot_id}: {exc}") from exc
    items = r.json()
    if not items:
        return None
    m = items[0]
    return AlphaFoldModel(
        uniprot_id=uniprot_id,
        model_version=str(m.get("latestVersion") or m.get("modelCreatedDate") or ""),
        pdb_url=m.get("pdbUrl"),
        cif_url=m.get("cifUrl"),
        pae_url=m.get("paeImageUrl") or m.get("paeDocUrl"),
        mean_plddt=m.get("globalMetricValue"),
        provenance=provenance("alphafold", f"{API}/{uniprot_id}", LICENSE, uniprot_id),
    )


def download_pdb(model: AlphaFoldModel) -> bytes:
    if not model.pdb_url:
        raise ConnectorError("AlphaFold model has no PDB URL")
    return http_get(model.pdb_url).content
