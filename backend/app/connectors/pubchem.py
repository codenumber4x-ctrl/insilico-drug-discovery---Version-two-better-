"""PubChem connector — compound lookup via PUG-REST.

REST: https://pubchem.ncbi.nlm.nih.gov/rest/pug
PubChem data is public domain.
"""
from __future__ import annotations

from pydantic import BaseModel

from app.connectors.base import ConnectorError, http_get, provenance
from app.schemas.common import Provenance

PUG = "https://pubchem.ncbi.nlm.nih.gov/rest/pug"
LICENSE = "public-domain"


class PubChemCompound(BaseModel):
    cid: int
    smiles: str | None = None
    inchikey: str | None = None
    iupac_name: str | None = None
    provenance: Provenance


def _props(cid_or_name: str, by: str) -> PubChemCompound | None:
    # by in {"name", "cid", "smiles", "inchikey"}
    # PubChem (2025+) renamed SMILES props: "SMILES" (isomeric) + "ConnectivitySMILES".
    props = "SMILES,ConnectivitySMILES,InChIKey,IUPACName"
    url = f"{PUG}/compound/{by}/{cid_or_name}/property/{props}/JSON"
    try:
        r = http_get(url)
    except Exception as exc:  # noqa: BLE001
        raise ConnectorError(f"PubChem lookup failed ({by}={cid_or_name}): {exc}") from exc
    rows = (r.json().get("PropertyTable") or {}).get("Properties") or []
    if not rows:
        return None
    p = rows[0]
    return PubChemCompound(
        cid=p["CID"],
        smiles=p.get("SMILES") or p.get("ConnectivitySMILES"),
        inchikey=p.get("InChIKey"),
        iupac_name=p.get("IUPACName"),
        provenance=provenance("pubchem", url, LICENSE, str(p["CID"])),
    )


def by_name(name: str) -> PubChemCompound | None:
    return _props(name, "name")


def by_cid(cid: int) -> PubChemCompound | None:
    return _props(str(cid), "cid")


def by_inchikey(inchikey: str) -> PubChemCompound | None:
    return _props(inchikey, "inchikey")
