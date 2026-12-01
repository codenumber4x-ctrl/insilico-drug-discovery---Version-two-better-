"""Central application configuration.

Settings are env-driven (``OPENFORGE_*``) via pydantic-settings. The artifact
store is intentionally referenced only through :class:`~app.services.artifact_store.ArtifactStore`
so the backing medium (local filesystem now, S3/MinIO later) can be swapped
without touching caller code.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="OPENFORGE_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- Database ---
    database_url: str = Field(
        default="postgresql+psycopg://openforge:openforge@localhost:5432/openforge"
    )

    # --- Redis / Celery ---
    redis_url: str = Field(default="redis://localhost:6379/0")
    celery_broker_url: str = Field(default="redis://localhost:6379/1")
    celery_result_backend: str = Field(default="redis://localhost:6379/2")

    # --- Artifact store ---
    # Local path or an s3://bucket/prefix URI (S3 backend is a drop-in later).
    artifact_root: str = Field(default="./data/artifacts")

    # --- External tool homes ---
    p2rank_home: str = Field(default="./third_party/p2rank_2.4.2")
    aizynth_data: str = Field(default="./aizynth_data")

    # --- Micromamba (for cross-env adapter invocation) ---
    micromamba_bin: str = Field(default="micromamba")
    mamba_root_prefix: str = Field(default="./.micromamba")
    # When true, run adapters in-process (tests / single-env dev) instead of
    # shelling out to `micromamba run -n <env>`.
    adapters_in_process: bool = Field(default=False)

    # --- API ---
    api_host: str = Field(default="0.0.0.0")
    api_port: int = Field(default=8000)
    cors_origins: str = Field(default="http://localhost:5173")

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def artifact_root_path(self) -> Path:
        """Resolved local path (meaningful only for the local FS backend)."""
        return Path(self.artifact_root).expanduser().resolve()

    @property
    def is_s3_artifacts(self) -> bool:
        return self.artifact_root.startswith("s3://")


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
