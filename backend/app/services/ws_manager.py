"""Lightweight WebSocket hub for streaming job logs/progress to the UI.

In-process pub/sub keyed by a topic (usually a job_id or run_id). Workers push
updates through Redis; a background task (M4) relays Redis messages into these
topics. For M1 the API can broadcast directly for local/dev flows.
"""
from __future__ import annotations

import asyncio
from collections import defaultdict

from fastapi import WebSocket


class WebSocketManager:
    def __init__(self) -> None:
        self._topics: dict[str, set[WebSocket]] = defaultdict(set)
        self._lock = asyncio.Lock()

    async def connect(self, topic: str, ws: WebSocket) -> None:
        await ws.accept()
        async with self._lock:
            self._topics[topic].add(ws)

    async def disconnect(self, topic: str, ws: WebSocket) -> None:
        async with self._lock:
            self._topics[topic].discard(ws)
            if not self._topics[topic]:
                self._topics.pop(topic, None)

    async def broadcast(self, topic: str, message: dict) -> None:
        dead: list[WebSocket] = []
        for ws in list(self._topics.get(topic, set())):
            try:
                await ws.send_json(message)
            except Exception:  # noqa: BLE001
                dead.append(ws)
        if dead:
            async with self._lock:
                for ws in dead:
                    self._topics[topic].discard(ws)


ws_manager = WebSocketManager()
