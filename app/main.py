"""FastAPI application entry point for the slot machine backend.

This module initialises the FastAPI application, mounts the static
frontend assets, sets up the WebSocket endpoint and ties together
the configuration, game engine and hardware abstraction layer. The
application is intended to run on a Raspberry Pi and expose a
WebSocket API to a React frontend running in kiosk mode on the
same device. A simple HTTP healthcheck is also provided for
supervision purposes.
"""

from __future__ import annotations

import os
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles

from .ws import WSManager
from .config.config import load_config
from .game.engine import GameEngine
from .hal.hal import HAL

app = FastAPI()

# Mount the compiled frontend from the ``static`` directory. When the
# frontend build outputs an ``index.html`` it will be served at ``/``.
static_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "static")
app.mount("/", StaticFiles(directory=static_dir, html=True), name="static")

# Load configuration from config.yaml. The configuration file is
# expected to live in the project root alongside this module. If
# environment variables override fields they will be applied during
# loading.
CFG_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "config.yaml")
cfg = load_config(CFG_PATH)

# Instantiate WebSocket manager, hardware abstraction layer and game engine.
ws_manager = WSManager()
hal = HAL(cfg)
engine = GameEngine(cfg, hal, ws_manager)


@app.get("/healthz")
async def healthz() -> dict[str, bool]:
    """Simple healthcheck endpoint.

    This endpoint can be used by systemd or other orchestration tools to
    verify that the process is running. It always returns ``{"ok": True}``.
    """
    return {"ok": True}


@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket) -> None:
    """Handle WebSocket connections from the frontend.

    Upon a new connection the game engine sends the current version,
    state and credit information to the client. Incoming messages are
    delegated to the game engine for processing. Disconnects are
    handled gracefully by unregistering the client from the WS manager.
    """
    await ws.accept()
    await ws_manager.register(ws)
    try:
        await engine.on_client_connected(ws)
        while True:
            msg = await ws.receive_json()
            await engine.on_ws_message(msg)
    except WebSocketDisconnect:
        await ws_manager.unregister(ws)