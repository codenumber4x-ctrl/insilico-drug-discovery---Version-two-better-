"""Seed demo data so the GUI is immediately interactive after `make dev`.

Idempotent: safe to run repeatedly. Creates a demo project, the ABL1 target,
and a handful of well-known kinase-inhibitor molecules (standardized + depicted
via the lightweight RDKit helpers).
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select

from app.db.models import Base, Molecule, MoleculeOrigin, Project, Target
from app.db.session import SessionLocal, engine
from app.services import chem_lite
from app.services.artifact_store import artifact_store

DEMO_PROJECT = "Demo — ABL1 Kinase"

# A few canonical kinase inhibitors for an interactive first run.
DEMO_MOLECULES = [
    ("Imatinib", "Cc1ccc(NC(=O)c2ccc(CN3CCN(C)CC3)cc2)cc1Nc1nccc(-c2cccnc2)n1"),
    ("Dasatinib", "Cc1nc(Nc2ncc(C(=O)Nc3c(C)cccc3Cl)s2)cc(N2CCN(CCO)CC2)n1"),
    ("Nilotinib", "Cc1cn(-c2cc(NC(=O)c3ccc(C)c(Nc4nccc(-c5cccnc5)n4)c3)cc(C(F)(F)F)c2)cn1"),
    ("Aspirin", "CC(=O)Oc1ccccc1C(=O)O"),
]


def seed() -> None:
    Base.metadata.create_all(engine)  # ensure tables exist (dev convenience)
    db = SessionLocal()
    try:
        project = db.scalar(select(Project).where(Project.name == DEMO_PROJECT))
        if project is None:
            project = Project(name=DEMO_PROJECT, description="Seeded ABL1 demo campaign.")
            db.add(project)
            db.flush()

        if not db.scalar(select(Target).where(Target.project_id == project.id)):
            db.add(
                Target(
                    project_id=project.id,
                    gene_symbol="ABL1",
                    uniprot_id="P00519",
                    organism="Homo sapiens",
                    annotations={"seed_pdb_id": "1IEP", "family": "Tyrosine kinase"},
                    provenance={"source": "seed"},
                )
            )

        for name, smiles in DEMO_MOLECULES:
            std = chem_lite.standardize(smiles)
            if std is None:
                continue
            exists = db.scalar(
                select(Molecule).where(
                    Molecule.project_id == project.id,
                    Molecule.inchikey == std["inchikey"],
                )
            )
            if exists:
                continue
            mol = Molecule(
                project_id=project.id,
                name=name,
                smiles=std["smiles"],
                inchikey=std["inchikey"],
                origin=MoleculeOrigin.chembl,
                descriptors=chem_lite.descriptors(std["smiles"]),
                provenance={"source": "seed", "at": datetime.now(timezone.utc).isoformat()},
            )
            db.add(mol)
            db.flush()
            svg = chem_lite.to_svg(std["smiles"])
            if svg:
                key = artifact_store.key(
                    "projects", project.id, "molecules", mol.id, "depiction.svg"
                )
                artifact_store.write_text(key, svg)
                mol.svg_artifact_key = key

        db.commit()
        n = db.scalar(select(Molecule).where(Molecule.project_id == project.id))
        print(f"Seeded project '{project.name}' ({project.id}).")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
