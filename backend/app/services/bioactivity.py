"""BioactivityIngestService — pull ChEMBL + BindingDB actives into the project.

Standardizes each ligand (RDKit), deduplicates molecules by canonical InChIKey
within the project, and records each measurement as an AssayRecord with full
source/license provenance. These actives feed Chemprop QSAR training (M3).
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.connectors import bindingdb, chembl
from app.db.models import AssayRecord, Molecule, MoleculeOrigin, Target
from app.services import chem_lite
from app.services.artifact_store import artifact_store


class BioactivityIngestService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def _get_or_create_molecule(
        self, project_id: str, smiles: str | None, origin: MoleculeOrigin
    ) -> Molecule | None:
        if not smiles:
            return None
        std = chem_lite.standardize(smiles)
        if std is None:
            return None
        inchikey = std["inchikey"]
        canonical = std["smiles"]

        if inchikey:
            existing = self.db.scalar(
                select(Molecule).where(
                    Molecule.project_id == project_id, Molecule.inchikey == inchikey
                )
            )
            if existing:
                return existing

        mol = Molecule(
            project_id=project_id,
            smiles=canonical,
            inchikey=inchikey,
            origin=origin,
            descriptors=chem_lite.descriptors(canonical),
            provenance={"ingested_at": datetime.now(timezone.utc).isoformat()},
        )
        self.db.add(mol)
        self.db.flush()
        svg = chem_lite.to_svg(canonical)
        if svg:
            key = artifact_store.key(
                "projects", project_id, "molecules", mol.id, "depiction.svg"
            )
            artifact_store.write_text(key, svg)
            mol.svg_artifact_key = key
        return mol

    def ingest(
        self,
        target: Target,
        *,
        use_chembl: bool = True,
        use_bindingdb: bool = True,
        limit_per_source: int = 300,
    ) -> dict[str, int]:
        if not target.uniprot_id:
            return {"molecules": 0, "assays": 0, "skipped": 0}

        counts = {"molecules": 0, "assays": 0, "skipped": 0}
        project_id = target.project_id

        records = []
        if use_chembl:
            try:
                records += [("chembl", a) for a in chembl.fetch_activities(
                    target.uniprot_id, limit=limit_per_source)]
            except Exception:  # noqa: BLE001
                pass
        if use_bindingdb:
            try:
                records += [("bindingdb", a) for a in bindingdb.fetch_activities(
                    target.uniprot_id, limit=limit_per_source)]
            except Exception:  # noqa: BLE001
                pass

        seen_mol_ids: set[str] = set()
        for source, act in records:
            mol = self._get_or_create_molecule(
                project_id, act.smiles, MoleculeOrigin(source)
            )
            if mol is None:
                counts["skipped"] += 1
                continue
            if mol.id not in seen_mol_ids:
                seen_mol_ids.add(mol.id)
                counts["molecules"] += 1

            self.db.add(
                AssayRecord(
                    target_id=target.id,
                    molecule_id=mol.id,
                    standard_type=act.standard_type,
                    standard_value=act.standard_value,
                    standard_units=getattr(act, "standard_units", None) or "nM",
                    pchembl_value=getattr(act, "pchembl_value", None),
                    relation=act.relation,
                    assay_description=getattr(act, "assay_description", None),
                    source=source,
                    source_id=act.source_id,
                    provenance=act.provenance.model_dump(mode="json"),
                )
            )
            counts["assays"] += 1

        self.db.commit()
        return counts
