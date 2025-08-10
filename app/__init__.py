"""Top level application package for the slot machine backend.

This package initialises the FastAPI application and houses all
submodules. The backend consists of several layers:

- ``config``: loading YAML configuration into dataclasses.
- ``game``: game state machine, random number generation, payout
  evaluation and credit API client.
- ``hal``: hardware abstraction layer wrapping GPIO drivers from the
  reference escape‑game‑machine project. Each class mirrors the
  behaviour of its counterpart while exposing an asyncio friendly
  interface. A mock implementation is provided for local development.
- ``ws``: WebSocket manager for broadcasting JSON messages to clients.

The FastAPI application itself is created in ``main.py``.
"""

__all__ = [
    "ws",
    "game",
    "hal",
    "config",
]