"""Simple tests for the WebSocket manager contract."""

import asyncio

import pytest

from app.ws import WSManager


class DummyWS:
    def __init__(self):
        self.sent = []
    async def send_json(self, payload):
        self.sent.append(payload)


@pytest.mark.asyncio
async def test_broadcast():
    ws_manager = WSManager()
    a = DummyWS()
    b = DummyWS()
    await ws_manager.register(a)
    await ws_manager.register(b)
    await ws_manager.broadcast({"t": "state", "state": "waiting_tag"})
    assert a.sent == [{"t": "state", "state": "waiting_tag"}]
    assert b.sent == [{"t": "state", "state": "waiting_tag"}]
    await ws_manager.unregister(a)
    await ws_manager.broadcast({"t": "heartbeat"})
    # only b should receive second message
    assert b.sent[-1] == {"t": "heartbeat"}