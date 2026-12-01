"""ChEMBL connector — experimental bioactivities (IC50/Ki/Kd/EC50 -> pChEMBL).

Uses the official ``chembl_webresource_client`` (MIT).
Data license: CC BY-SA 3.0 — tagged on every record for license-safety.
"""
from __future__ import annotations

from datetime import datetime, timezone

from pydantic import BaseModel

from app.schemas.common import Provenance

LICENSE = "CC-BY-SA-3.0"
BASE_URL = "https://www.ebi.ac.uk/chembl"
ACTIVITY_TYPES = ["IC50", "Ki", "Kd", "EC50"]


class Bioactivity(BaseModel):
    source: str = "chembl"
    source_id: str | None = None          # activity_id
    molecule_chembl_id: str | None = None
    smiles: str | None = None
    standard_type: str | None = None
    standard_value: float | None = None
    standard_units: str | None = None
    relation: str | None = None
    pchembl_value: float | None = None
    assay_description: str | None = None
    provenance: Provenance


def _prov(source_id: str | None) -> Provenance:
    return Provenance(
        source="chembl", source_id=source_id, url=BASE_URL, license=LICENSE,
        retrieved_at=datetime.now(timezone.utc),
    )


def resolve_target(uniprot_id: str) -> str | None:
    """Return the ChEMBL target id for a UniProt accession."""
    from chembl_webresource_client.new_client import new_client

    targets = new_client.target.filter(
        target_components__accession=uniprot_id
    ).only("target_chembl_id", "target_type", "pref_name")
    for t in targets:
        if t.get("target_chembl_id"):
            return t["target_chembl_id"]
    return None


def fetch_activities(uniprot_id: str, limit: int = 500) -> list[Bioactivity]:
    """Fetch potency activities for a target (by UniProt), as pChEMBL where available."""
    from chembl_webresource_client.new_client import new_client

    target_chembl_id = resolve_target(uniprot_id)
    if not target_chembl_id:
        return []

    acts = (
        new_client.activity
        .filter(target_chembl_id=target_chembl_id)
        .filter(standard_type__in=ACTIVITY_TYPES)
        .only(
            "activity_id", "molecule_chembl_id", "canonical_smiles",
            "standard_type", "standard_value", "standard_units",
            "standard_relation", "pchembl_value", "assay_description",
        )
    )

    out: list[Bioactivity] = []
    for a in acts:
        out.append(
            Bioactivity(
                source_id=str(a.get("activity_id")),
                molecule_chembl_id=a.get("molecule_chembl_id"),
                smiles=a.get("canonical_smiles"),
                standard_type=a.get("standard_type"),
                standard_value=_to_float(a.get("standard_value")),
                standard_units=a.get("standard_units"),
                relation=a.get("standard_relation"),
                pchembl_value=_to_float(a.get("pchembl_value")),
                assay_description=a.get("assay_description"),
                provenance=_prov(str(a.get("activity_id"))),
            )
        )
        if len(out) >= limit:
            break
    return out


def _to_float(v) -> float | None:
    try:
        return float(v) if v is not None else None
    except (TypeError, ValueError):
        return None
