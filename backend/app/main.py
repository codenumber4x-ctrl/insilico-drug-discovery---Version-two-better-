"""OpenForge-CADD FastAPI application entrypoint.

Mounts resource routers and a WebSocket endpoint for live job log/progress
streaming. Run with: ``uvicorn app.main:app --reload`` inside openforge-api.
"""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.routers import jobs, molecules, pipelines, projects, targets, tools, triage
from app.services.chem_lite import rdkit_available
from app.services.ws_manager import ws_manager


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup hook (Redis relay task is attached in M4). Yield to serve.
    yield


app = FastAPI(
    title="OpenForge-CADD API",
    version="0.1.0",
    description="Automated Drug Discovery Platform & Interactive Web Workbench.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

for r in (projects, targets, molecules, tools, pipelines, jobs, triage):
    app.include_router(r.router)


@app.get("/health", tags=["meta"])
def health() -> dict:
    return {
        "status": "ok",
        "service": "openforge-cadd",
        "version": app.version,
        "rdkit": rdkit_available(),
    }


@app.websocket("/ws/jobs/{topic}")
async def ws_jobs(websocket: WebSocket, topic: str) -> None:
    """Subscribe to live updates for a job_id or run_id topic."""
    await ws_manager.connect(topic, websocket)
    try:
        while True:
            # Keep the socket open; inbound client pings are ignored.
            await websocket.receive_text()
    except WebSocketDisconnect:
        await ws_manager.disconnect(topic, websocket)
