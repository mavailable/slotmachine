"""Mock hardware abstraction layer for local development and testing.

This mock HAL simulates the behaviour of the physical components without
requiring GPIO access. It exposes the same callbacks and methods as
the real :class:`HAL` but prints actions to the console. The mock
credit client simply stores balances in an in‑memory dictionary.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Callable, Dict, Optional, Set

from ..config.config import Config


class MockCreditClient:
    """In‑memory credit client for testing."""
    def __init__(self) -> None:
        self.balances: Dict[str, int] = {}

    async def get(self, uid: str) -> int:
        return self.balances.get(uid, 1000)

    async def debit(self, uid: str, amount: int, tx_id: Optional[str] = None) -> bool:
        bal = self.balances.get(uid, 1000)
        if bal < amount:
            return False
        self.balances[uid] = bal - amount
        return True

    async def credit(self, uid: str, amount: int, tx_id: Optional[str] = None) -> bool:
        bal = self.balances.get(uid, 1000)
        self.balances[uid] = bal + amount
        return True


class MockHAL:
    """Mock implementation of the HAL for development and testing."""

    def __init__(self, cfg: Config) -> None:
        self.cfg = cfg
        self.credit_client = MockCreditClient()
        # callbacks set by GameEngine
        self.on_tag_present: Optional[Callable[[str], None]] = None
        self.on_tag_gone: Optional[Callable[[str], None]] = None
        self.on_button_start: Optional[Callable[[], None]] = None
        self.on_button_lock: Optional[Callable[[int], None]] = None
        # path to payouts file used by evaluate()
        import os
        self.payouts_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "..", "payouts.yaml")
        self.logger = logging.getLogger(f"{__name__}.{self.__class__.__name__}")
        if not self.logger.handlers:
            handler = logging.StreamHandler()
            self.logger.addHandler(handler)
            self.logger.setLevel(logging.INFO)

    async def start(self) -> None:
        """Start mock hardware tasks (none in this implementation)."""
        # nothing to start
        return

    # LED strip effect helpers
    async def strip_effect_idle(self) -> None:
        self.logger.info("LED strip idle effect (mock)")

    async def strip_effect_rolling(self) -> None:
        self.logger.info("LED strip rolling effect (mock)")

    async def victory_feedback(self) -> None:
        self.logger.info("Victory feedback: flash green and open lock (mock)")

    async def defeat_feedback(self) -> None:
        self.logger.info("Defeat feedback: flash red (mock)")

    async def reset_feedback(self) -> None:
        self.logger.info("Reset feedback (mock)")

    # For tests we can manually trigger callbacks
    def trigger_tag_present(self, uid: str) -> None:
        if self.on_tag_present:
            self.on_tag_present(uid)

    def trigger_tag_gone(self, uid: str) -> None:
        if self.on_tag_gone:
            self.on_tag_gone(uid)

    def trigger_start_button(self) -> None:
        if self.on_button_start:
            self.on_button_start()

    def trigger_lock_button(self, idx: int) -> None:
        if self.on_button_lock:
            self.on_button_lock(idx)