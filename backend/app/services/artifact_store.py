"""ArtifactStore — content-addressed-ish file store for run outputs.

A deliberately tiny interface so the backend never hard-codes a filesystem.
Today: :class:`LocalArtifactStore` under ``data/artifacts``. Later: an
``S3ArtifactStore`` with the identical surface swaps in with no caller changes.

Key convention (hierarchical, S3-prefix friendly)::

    projects/{project_id}/runs/{job_id}/{name}
    projects/{project_id}/structures/{structure_id}/{name}
    projects/{project_id}/molecules/{inchikey}/{name}

Callers store/receive **keys** (strings); only workers that must hand a real
path to an external CLI (Vina, P2Rank) call :meth:`local_path`.
"""
from __future__ import annotations

import shutil
from abc import ABC, abstractmethod
from pathlib import Path

from app.config import settings


class ArtifactStore(ABC):
    @abstractmethod
    def write_bytes(self, key: str, data: bytes) -> str: ...

    @abstractmethod
    def write_text(self, key: str, text: str, encoding: str = "utf-8") -> str: ...

    @abstractmethod
    def read_bytes(self, key: str) -> bytes: ...

    @abstractmethod
    def read_text(self, key: str, encoding: str = "utf-8") -> str: ...

    @abstractmethod
    def exists(self, key: str) -> bool: ...

    @abstractmethod
    def delete(self, key: str) -> None: ...

    @abstractmethod
    def local_path(self, key: str, materialize: bool = True) -> Path:
        """Return a real local path for `key`.

        For the local backend this is the direct path. An S3 backend would
        download to a temp dir when ``materialize`` is True so an external CLI
        can read it.
        """

    @abstractmethod
    def put_file(self, key: str, src: str | Path) -> str:
        """Copy an existing local file into the store under `key`."""

    @staticmethod
    def key(*parts: str) -> str:
        """Join path parts into a normalized forward-slash key."""
        cleaned = [str(p).strip("/") for p in parts if str(p).strip("/")]
        return "/".join(cleaned)


class LocalArtifactStore(ArtifactStore):
    def __init__(self, root: str | Path | None = None) -> None:
        self.root = Path(root or settings.artifact_root).expanduser().resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _resolve(self, key: str) -> Path:
        # Prevent path traversal outside the store root.
        p = (self.root / key).resolve()
        if not str(p).startswith(str(self.root)):
            raise ValueError(f"Artifact key escapes store root: {key!r}")
        return p

    def write_bytes(self, key: str, data: bytes) -> str:
        p = self._resolve(key)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
        return key

    def write_text(self, key: str, text: str, encoding: str = "utf-8") -> str:
        return self.write_bytes(key, text.encode(encoding))

    def read_bytes(self, key: str) -> bytes:
        return self._resolve(key).read_bytes()

    def read_text(self, key: str, encoding: str = "utf-8") -> str:
        return self.read_bytes(key).decode(encoding)

    def exists(self, key: str) -> bool:
        return self._resolve(key).exists()

    def delete(self, key: str) -> None:
        p = self._resolve(key)
        if p.is_dir():
            shutil.rmtree(p, ignore_errors=True)
        elif p.exists():
            p.unlink()

    def local_path(self, key: str, materialize: bool = True) -> Path:
        p = self._resolve(key)
        if materialize:
            p.parent.mkdir(parents=True, exist_ok=True)
        return p

    def put_file(self, key: str, src: str | Path) -> str:
        p = self._resolve(key)
        p.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, p)
        return key


def get_artifact_store() -> ArtifactStore:
    """Factory — returns the configured backend.

    S3 is wired here later::

        if settings.is_s3_artifacts:
            return S3ArtifactStore(settings.artifact_root)
    """
    if settings.is_s3_artifacts:
        raise NotImplementedError(
            "S3ArtifactStore is a Phase-2 drop-in; configure a local path for now."
        )
    return LocalArtifactStore(settings.artifact_root)


# Module-level singleton for convenience in request handlers / workers.
artifact_store: ArtifactStore = get_artifact_store()
