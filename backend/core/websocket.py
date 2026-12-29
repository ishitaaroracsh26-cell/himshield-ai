"""WebSocket connection manager for real-time alerts, incidents, and sync status."""
from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any, Dict, Set

from fastapi import WebSocket

logger = logging.getLogger("himshield.ws")


class RealtimeManager:
    def __init__(self) -> None:
        self._connections: Set[WebSocket] = set()

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        self._connections.add(websocket)
        await self.send_personal(
            websocket,
            {
                "event": "connected",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "message": "Connected to HimShield AI realtime stream.",
            },
        )

    def disconnect(self, websocket: WebSocket) -> None:
        self._connections.discard(websocket)

    async def send_personal(self, websocket: WebSocket, payload: Dict[str, Any]) -> None:
        try:
            await websocket.send_text(json.dumps(payload, default=str))
        except Exception:
            self.disconnect(websocket)

    async def broadcast(self, event: str, data: Any) -> None:
        if not self._connections:
            return
        message = json.dumps(
            {
                "event": event,
                "data": data,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
            default=str,
        )
        dead: Set[WebSocket] = set()
        for conn in list(self._connections):
            try:
                await conn.send_text(message)
            except Exception as exc:
                logger.debug("Removing dead websocket client: %s", exc)
                dead.add(conn)
        for conn in dead:
            self._connections.discard(conn)

    @property
    def active_count(self) -> int:
        return len(self._connections)


realtime_manager = RealtimeManager()
