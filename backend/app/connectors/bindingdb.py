"""BindingDB connector — experimental bioactivities by UniProt.

REST: https://bindingdb.org/rest/getLigandsByUniprots?uniprot={acc}&response=application/json
Data license: CC BY 3.0 (BindingDB) — tagged on every record.

Affinity strings arrive like "50", "<1.000", ">10000" (nM); we split the
relation from the numeric value.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone

from pydantic import BaseModel

from app.connectors.base import ConnectorError, http_get, provenance
from app.schemas.common import Provenance

REST = "https://bindingdb.org/rest/getLigandsByUniprots"
LICENSE = "CC-BY-3.0"
_REL_RE = re.compile(r"^\s*([<>=~]*)\s*([\d.]+)")


class Bioactivity(BaseModel):
    source: str = "bindingdb"
    source_id: str | None = None          # monomer id
    smiles: str | None = None
    standard_type: str | None = None      # Ki/Kd/IC50/EC50
    standard_value: float | None = None   # nM
    standard_units: str | None = "nM"
    relation: str | None = None
    pmid: str | None = None
    doi: str | None = None
    provenance: Provenance


def _parse_affinity(raw: str | None) -> tuple[str | None, float | None]:
    if not raw:
        return None, None
    m = _REL_RE.match(str(raw))
    if not m:
        return None, None
    rel = m.group(1) or "="
    try:
        return rel, float(m.group(2))
    except ValueError:
        return rel, None


def fetch_activities(uniprot_id: str, cutoff_nm: int = 10000, limit: int = 500) -> list[Bioactivity]:
    """Fetch BindingDB affinities for a UniProt target (<= cutoff_nm)."""
    url = f"{REST}?uniprot={uniprot_id}&cutoff={cutoff_nm}&response=application/json"
    try:
        r = http_get(url)
    except Exception as exc:  # noqa: BLE001
        raise ConnectorError(f"BindingDB fetch failed for {uniprot_id}: {exc}") from exc

    data = r.json()
    # NB: BindingDB's JSON key is misspelled upstream ("getLindsByUniprots...").
    resp = (
        data.get("getLindsByUniprotsResponse")
        or data.get("getLigandsByUniprotsResponse")
        or {}
    )
    affinities = resp.get("affinities", []) or []

    out: list[Bioactivity] = []
    for a in affinities[:limit]:
        rel, val = _parse_affinity(a.get("affinity"))
        out.append(
            Bioactivity(
                source_id=str(a.get("monomerid")) if a.get("monomerid") else None,
                smiles=a.get("smile"),
                standard_type=a.get("affinity_type"),
                standard_value=val,
                relation=rel,
                pmid=a.get("pmid") or None,
                doi=a.get("doi") or None,
                provenance=provenance(
                    "bindingdb", url, LICENSE, str(a.get("monomerid") or "")
                ),
            )
        )
    return out
