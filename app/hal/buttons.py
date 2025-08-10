"""Physical button input handler.

This class is adapted from the reference ``escape‑game‑machine`` project
and wraps six push buttons connected to GPIO pins configured with
internal pull‑up resistors. Button presses are detected on the falling
edge (active low) and debounced in software. A user provided
callback can be invoked for each press. See ``io_map.py`` for the
default pin assignments. The class uses asyncio to avoid blocking
the main event loop when polling the GPIO.
"""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Callable, List, Optional, Union, Coroutine, Any

try:
    import RPi.GPIO as GPIO  # type: ignore
except ImportError:
    # fallback dummy GPIO for development off Pi
    class _DummyGPIO:
        BCM = OUT = IN = PUD_UP = HIGH = LOW = 0

        def setwarnings(self, flag: bool) -> None:
            pass

        def setmode(self, mode: int) -> None:
            pass

        def setup(self, pin: int, mode: int, pull_up_down: int = None) -> None:
            pass

        def input(self, pin: int) -> bool:
            return True

        def cleanup(self, pins=None) -> None:
            pass

    GPIO = _DummyGPIO()  # type: ignore

from .io_map import BUTTON_PINS


class Buttons:
    """Manage six physical buttons with debounce.

    Args:
        pins: List of six BCM pin numbers. Defaults to ``BUTTON_PINS``.
        debounce_time: Debounce period in seconds (default 0.05s).
        on_press: Optional callback invoked when a button is pressed.
            Receives the BCM pin number as its only argument.
    """

    def __init__(self, pins: Optional[List[int]] = None, debounce_time: float = 0.05, on_press: Optional[Union[Callable[[int], None], Callable[[int], Coroutine[Any, Any, None]]]] = None) -> None:
        self.pins: List[int] = pins if pins is not None else list(BUTTON_PINS)
        if len(self.pins) != 6:
            raise ValueError("Buttons requires exactly six pins")
        self.debounce_time = debounce_time
        self.on_press = on_press
        # internal state
        self._running: bool = False
        self._task: Optional[asyncio.Task] = None
        self._last_states: List[bool] = [True] * len(self.pins)
        self._last_times: List[float] = [0.0] * len(self.pins)
        # logger
        self.logger = logging.getLogger(f"{__name__}.{self.__class__.__name__}")
        if not self.logger.handlers:
            handler = logging.StreamHandler()
            self.logger.addHandler(handler)
            self.logger.setLevel(logging.INFO)
        # setup GPIO
        GPIO.setwarnings(False)
        GPIO.setmode(GPIO.BCM)
        for pin in self.pins:
            GPIO.setup(pin, GPIO.IN, pull_up_down=GPIO.PUD_UP)

    async def start(self) -> None:
        """Begin monitoring the buttons asynchronously."""
        if self._running:
            raise RuntimeError("Buttons monitoring already running")
        self._running = True
        self._task = asyncio.create_task(self._monitor())
        try:
            await self._task
        except asyncio.CancelledError:
            # expected during shutdown
            pass
        finally:
            self._task = None
            self._running = False

    async def stop(self) -> None:
        """Stop monitoring and release GPIO resources."""
        if not self._running:
            return
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        # cleanup pins
        GPIO.cleanup(self.pins)

    async def _monitor(self) -> None:
        """Poll the button states periodically and debounce presses."""
        while self._running:
            now = time.monotonic()
            for idx, pin in enumerate(self.pins):
                state = GPIO.input(pin)
                last_state = self._last_states[idx]
                last_time = self._last_times[idx]
                if last_state and not state:
                    # falling edge detected
                    if (now - last_time) >= self.debounce_time:
                        self._last_times[idx] = now
                        if self.on_press:
                            try:
                                result = self.on_press(pin)
                                # If the callback returns a coroutine, await it
                                if asyncio.iscoroutine(result):
                                    await result
                            except Exception as exc:
                                self.logger.error("Error in button callback: %s", exc)
                self._last_states[idx] = state
            # yield control
            await asyncio.sleep(0.01)