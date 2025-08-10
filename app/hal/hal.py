"""High level orchestration of all hardware components.

The :class:`HAL` class brings together the individual drivers for
buttons, LEDs, LED strip, lock and RFID reader. It also owns the
credit client used by the game engine. The HAL exposes callback
attributes that the game engine can assign to react to hardware
events. When started, it sets up the underlying hardware modules and
begins polling loops where necessary. It also provides helper
methods for common feedback patterns (e.g. victory, defeat).
"""

from __future__ import annotations

import asyncio
import logging
import os
from typing import Callable, Optional

from ..config.config import Config
from ..game.credit_client import CreditClient
from .buttons import Buttons
from .leds import LEDs
from .lock import Lock
from .ledstrip import LEDStrip
from .rfid import RFIDReader
from .io_map import BUTTON_PINS


class HAL:
    """Hardware abstraction layer orchestrating all components."""

    def __init__(self, cfg: Config) -> None:
        self.cfg = cfg
        # instantiate components
        self.buttons = Buttons(on_press=self._handle_button_press)
        self.leds = LEDs(active_low=True)
        # lock: 12V, default active_high False due to inverted MOSFET (per reference)
        self.lock = Lock(active_high=False)
        self.strip = LEDStrip(num_pixels=60)  # number of pixels configurable but fixed here
        self.rfid = RFIDReader(on_tag_present=self._handle_tag_present, on_tag_gone=self._handle_tag_gone)
        # credit client
        self.credit_client = CreditClient(cfg.credit_api)
        # callbacks to be set by GameEngine
        self.on_tag_present: Optional[Callable[[str], None]] = None
        self.on_tag_gone: Optional[Callable[[str], None]] = None
        self.on_button_start: Optional[Callable[[], None]] = None
        self.on_button_lock: Optional[Callable[[int], None]] = None
        # compute payouts path relative to project root
        root = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
        self.payouts_path = os.path.join(root, "payouts.yaml")
        # logger
        self.logger = logging.getLogger(f"{__name__}.{self.__class__.__name__}")
        if not self.logger.handlers:
            handler = logging.StreamHandler()
            self.logger.addHandler(handler)
            self.logger.setLevel(logging.INFO)

    async def start(self) -> None:
        """Start monitoring hardware components."""
        # start LED strip (may require root)
        await self.strip.start()
        # start idle animation
        await self.strip.effect_idle()
        # start buttons and RFID reader concurrently
        tasks = []
        tasks.append(asyncio.create_task(self.buttons.start()))
        tasks.append(asyncio.create_task(self.rfid.start()))
        # wait for tasks to finish (they usually run forever until cancelled)
        await asyncio.gather(*tasks, return_exceptions=True)

    async def _handle_button_press(self, pin: int) -> None:
        """Internal callback invoked when a button is pressed."""
        try:
            idx = BUTTON_PINS.index(pin)
        except ValueError:
            return
        # last index (5) corresponds to Start button
        if idx == 5:
            if self.on_button_start:
                await self._call_noarg(self.on_button_start)
        else:
            if self.on_button_lock:
                await self._call_with_arg(self.on_button_lock, idx)

    async def _call_noarg(self, cb: Callable[[], None]) -> None:
        res = cb()
        if asyncio.iscoroutine(res):
            await res

    async def _call_with_arg(self, cb: Callable[[int], None], idx: int) -> None:
        res = cb(idx)
        if asyncio.iscoroutine(res):
            await res

    async def _handle_tag_present(self, uid: str) -> None:
        if self.on_tag_present:
            res = self.on_tag_present(uid)
            if asyncio.iscoroutine(res):
                await res

    async def _handle_tag_gone(self, uid: str) -> None:
        if self.on_tag_gone:
            res = self.on_tag_gone(uid)
            if asyncio.iscoroutine(res):
                await res

    # LED strip effects delegated to LEDStrip
    async def strip_effect_idle(self) -> None:
        await self.strip.effect_idle()

    async def strip_effect_rolling(self) -> None:
        await self.strip.effect_rolling()

    async def victory_feedback(self) -> None:
        """Show victory animation and open the lock."""
        # flash green LEDs (12V) and LED strip
        await self.leds.turn_on()  # turn on all MOSFET driven LEDs
        await self.strip.effect_win()
        # pulse lock
        try:
            await self.lock.activate(self.cfg.game.spin_ms / 1000.0 if self.cfg.game.spin_ms / 1000.0 < self.lock.max_activation_time else self.lock.max_activation_time)
        except Exception:
            pass
        await self.leds.turn_off()

    async def defeat_feedback(self) -> None:
        """Show defeat animation."""
        # flash red on strip
        await self.strip.effect_defeat()
        # blink LEDs quickly
        await self.leds.blink([0.2, 0.2], count=2)

    async def reset_feedback(self) -> None:
        """Reset LEDs and lock to idle state."""
        await self.leds.turn_off()
        await self.strip.effect_idle()
        await self.lock.deactivate()