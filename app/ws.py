"""WebSocket manager for broadcasting JSON messages to connected clients.

The frontend communicates with the backend exclusively via WebSockets.
This module provides a simple manager that keeps track of active
connections and exposes methods for broadcasting JSON payloads.
All operations are asyncio aware and protect shared state with an
``asyncio.Lock`` to avoid race conditions when adding or removing
clients.
"""

from __future__ import annotations

import asyncio
from typing import Set
from fastapi import WebSocket


class WSManager:
    """Manage WebSocket connections and broadcasting.

    This class maintains a set of connected WebSocket clients. New
    clients are registered via :meth:`register`, removed via
    :meth:`unregister` and messages are broadcast to all clients via
    :meth:`broadcast`. The broadcast method does not raise exceptions
    if sending fails – instead, exceptions are collected and ignored
    to avoid aborting broadcasts due to one faulty client.
    """

    def __init__(self) -> None:
        self._clients: Set[WebSocket] = set()
        self._lock = asyncio.Lock()

    async def register(self, ws: WebSocket) -> None:
        """Register a new WebSocket client.

        Args:
            ws: The WebSocket to register.
        """
        async with self._lock:
            self._clients.add(ws)

    async def unregister(self, ws: WebSocket) -> None:
        """Unregister a WebSocket client.

        Args:
            ws: The WebSocket to remove.
        """
        async with self._lock:
            self._clients.discard(ws)

    async def broadcast(self, payload: dict) -> None:
        """Broadcast a JSON payload to all connected clients.

        The method gathers send coroutines concurrently and swallows any
        exceptions. If a client fails to send a message (e.g. due to
        disconnect), the exception is logged by FastAPI but ignored here.

        Args:
            payload: A JSON‑serialisable dictionary.
        """
        async with self._lock:
            coros = [c.send_json(payload) for c in list(self._clients)]
        # Use return_exceptions=True to ignore failures; they'll be logged
        await asyncio.gather(*coros, return_exceptions=True)