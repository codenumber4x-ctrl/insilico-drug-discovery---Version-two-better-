"""Shared connector plumbing: retrying HTTP client + provenance helpers.

Every connector tags returned data with a :class:`~app.schemas.common.Provenance`
record (source, url, data license, retrieved_at) so license-safety is auditable
end to end. Data licenses (CC-BY, CC-BY-SA) are tracked separately from the
code licenses of the libraries — important for commercial viability.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential

from app.schemas.common import Provenance

DEFAULT_TIMEOUT = 30.0
_UA = {"User-Agent": "OpenForge-CADD/0.1 (research workbench)"}


def _now() -> datetime:
    return datetime.now(timezone.utc)


@retry(stop=stop_after_attempt(4), wait=wait_exponential(multiplier=0.5, max=8), reraise=True)
def http_get(url: str, params: dict | None = None, headers: dict | None = None) -> httpx.Response:
    with httpx.Client(timeout=DEFAULT_TIMEOUT, follow_redirects=True) as c:
        r = c.get(url, params=params, headers={**_UA, **(headers or {})})
        r.raise_for_status()
        return r


@retry(stop=stop_after_attempt(4), wait=wait_exponential(multiplier=0.5, max=8), reraise=True)
def http_post_json(url: str, json: dict, headers: dict | None = None) -> httpx.Response:
    with httpx.Client(timeout=DEFAULT_TIMEOUT, follow_redirects=True) as c:
        r = c.post(url, json=json, headers={**_UA, **(headers or {})})
        r.raise_for_status()
        return r


def provenance(
    source: str,
    url: str,
    license: str | None = None,
    source_id: str | None = None,
    **extra: Any,
) -> Provenance:
    return Provenance(
        source=source,
        source_id=source_id,
        url=url,
        license=license,
        retrieved_at=_now(),
        extra=extra,
    )


class ConnectorError(RuntimeError):
    """Raised when an external data source cannot satisfy a request."""
