"""Unit tests for the game engine state transitions."""

import asyncio

import pytest

from app.config.config import load_config
from app.game.engine import GameEngine
from app.game.models import State
from app.hal.mock_hal import MockHAL
from app.ws import WSManager


@pytest.mark.asyncio
async def test_state_cycle(monkeypatch):
    """Simulate a simple game cycle: tag present → start → spin → result."""
    cfg = load_config("config.yaml")
    hal = MockHAL(cfg)
    ws = WSManager()
    engine = GameEngine(cfg, hal, ws)
    # allow the HAL to start (it's a no‑op in the mock)
    await asyncio.sleep(0)
    # present RFID tag
    hal.trigger_tag_present("uid123")
    await asyncio.sleep(0)
    assert engine.state == State.WAITING_START
    assert engine.session is not None
    # press start
    hal.trigger_start_button()
    # wait for spin duration plus a buffer
    await asyncio.sleep(cfg.game.spin_ms / 1000 + 1)
    # state should be waiting_start again
    assert engine.state == State.WAITING_START
    # credit should have been debited and possibly credited
    assert engine.session.credit <= 1000
    # simulate tag gone
    hal.trigger_tag_gone("uid123")
    await asyncio.sleep(0)
    assert engine.state == State.WAITING_TAG