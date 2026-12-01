"""TargetResolveService — turn an identifier into a fully-populated Target.

Orchestrates connectors (UniProt + Open Targets + RCSB + AlphaFold) and
persists a Target with its experimental structures and an AlphaFold fallback,
each provenance-tagged. Coordinate files are fetched lazily (at prep/open time)
to keep resolution fast.
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.connectors import alphafold_db, opentargets, rcsb_pdb, uniprot
from app.db.models import Structure, StructureSource, Target

MAX_EXPERIMENTAL = 6


class TargetResolveService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def resolve(
        self,
        project_id: str,
        *,
        gene_symbol: str | None = None,
        uniprot_id: str | None = None,
        pdb_id: str | None = None,
    ) -> Target:
        accession = self._determine_accession(gene_symbol, uniprot_id, pdb_id)

        entry = uniprot.fetch_entry(accession) if accession else None
        target = self._upsert_target(project_id, entry, gene_symbol, accession)

        # Open Targets enrichment (best-effort; never fails resolution).
        symbol = (entry.gene_symbol if entry else None) or gene_symbol
        if symbol:
            try:
                ot = opentargets.fetch_target(symbol)
                if ot:
                    # Reassign (not in-place mutate) so SQLAlchemy tracks the JSON change.
                    target.annotations = {
                        **(target.annotations or {}),
                        "opentargets": {
                            "ensembl_id": ot.ensembl_id,
                            "approved_name": ot.approved_name,
                            "tractability": ot.tractability,
                            "diseases": [d.model_dump() for d in ot.associated_diseases],
                        },
                    }
                    target.provenance = {
                        **(target.provenance or {}),
                        "opentargets": ot.provenance.model_dump(mode="json"),
                    }
            except Exception:  # noqa: BLE001
                pass

        self._attach_structures(target, accession, seed_pdb=pdb_id)
        self.db.commit()
        self.db.refresh(target)
        return target

    # -------------------------------------------------- internals
    def _determine_accession(self, gene, uni, pdb) -> str | None:
        if uni:
            return uni
        if gene:
            e = uniprot.search_by_gene(gene)
            if e:
                return e.uniprot_id
        if pdb:
            return rcsb_pdb.uniprot_for_pdb(pdb)
        return None

    def _upsert_target(self, project_id, entry, gene_symbol, accession) -> Target:
        existing = None
        if accession:
            existing = self.db.scalar(
                select(Target).where(
                    Target.project_id == project_id, Target.uniprot_id == accession
                )
            )
        target = existing or Target(project_id=project_id)
        if entry:
            target.uniprot_id = entry.uniprot_id
            target.gene_symbol = entry.gene_symbol or gene_symbol
            target.organism = entry.organism
            target.sequence = entry.sequence
            target.annotations = {
                **(target.annotations or {}),
                "protein_name": entry.protein_name,
                "is_kinase": entry.is_kinase,
                "is_gpcr": entry.is_gpcr,
                "families": entry.families,
                "domains": entry.domains,
            }
            target.provenance = {
                **(target.provenance or {}),
                "uniprot": entry.provenance.model_dump(mode="json"),
            }
        else:
            target.gene_symbol = target.gene_symbol or gene_symbol
            target.uniprot_id = target.uniprot_id or accession
        if existing is None:
            self.db.add(target)
        self.db.flush()
        return target

    def _has_structure(self, target_id: str, identifier: str) -> bool:
        return self.db.scalar(
            select(Structure).where(
                Structure.target_id == target_id, Structure.identifier == identifier
            )
        ) is not None

    def _attach_structures(self, target: Target, accession: str | None, seed_pdb: str | None):
        pdb_ids: list[str] = []
        if seed_pdb:
            pdb_ids.append(seed_pdb.upper())
        if accession:
            try:
                for s in rcsb_pdb.best_structures(accession, limit=MAX_EXPERIMENTAL):
                    if s.pdb_id not in pdb_ids:
                        pdb_ids.append(s.pdb_id)
            except Exception:  # noqa: BLE001
                pass

        for pid in pdb_ids[:MAX_EXPERIMENTAL]:
            if self._has_structure(target.id, pid):
                continue
            try:
                s = rcsb_pdb.fetch_entry(pid)
            except Exception:  # noqa: BLE001
                continue
            self.db.add(
                Structure(
                    target_id=target.id,
                    source=StructureSource.rcsb,
                    identifier=s.pdb_id,
                    title=s.title,
                    resolution=s.resolution,
                    method=s.method,
                    has_ligand=s.has_ligand,
                    prep_meta={"ligands": s.ligands, "download_url": s.download_url},
                    provenance=s.provenance.model_dump(mode="json"),
                )
            )

        # AlphaFold fallback.
        if accession and not self._has_structure(target.id, accession):
            try:
                m = alphafold_db.fetch_model(accession)
                if m:
                    self.db.add(
                        Structure(
                            target_id=target.id,
                            source=StructureSource.alphafold,
                            identifier=accession,
                            title=f"AlphaFold model ({accession})",
                            method="PREDICTED",
                            plddt_mean=m.mean_plddt,
                            prep_meta={"pdb_url": m.pdb_url, "cif_url": m.cif_url,
                                       "version": m.model_version},
                            provenance=m.provenance.model_dump(mode="json"),
                        )
                    )
            except Exception:  # noqa: BLE001
                pass
