"""Driver for an electromagnetic lock.

This class controls a 12 V electromagnetic lock via a single GPIO pin.
It limits the activation duration to prevent overheating and supports
asynchronous activation and deactivation. The implementation is
adapted directly from the reference project.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Optional

try:
    import RPi.GPIO as GPIO  # type: ignore
except ImportError:
    class _DummyGPIO:
        BCM = OUT = IN = PUD_UP = HIGH = LOW = 0
        def setwarnings(self, flag: bool) -> None:
            pass
        def setmode(self, mode: int) -> None:
            pass
        def setup(self, pin: int, mode: int) -> None:
            pass
        def output(self, pin: int, state: int) -> None:
            pass
        def cleanup(self, pins=None) -> None:
            pass
    GPIO = _DummyGPIO()  # type: ignore

from .io_map import LOCK_PIN


class Lock:
    """Control an electromagnetic lock on a GPIO pin."""

    def __init__(self, pin: int = LOCK_PIN, max_activation_time: float = 2.0, active_high: bool = True) -> None:
        self.pin = pin
        self.max_activation_time = max_activation_time
        self.active_high = active_high
        self._active: bool = False
        self._activation_task: Optional[asyncio.Task] = None
        self.logger = logging.getLogger(f"{__name__}.{self.__class__.__name__}")
        if not self.logger.handlers:
            handler = logging.StreamHandler()
            self.logger.addHandler(handler)
            self.logger.setLevel(logging.INFO)
        GPIO.setwarnings(False)
        GPIO.setmode(GPIO.BCM)
        GPIO.setup(self.pin, GPIO.OUT)
        # ensure lock is off
        off_state = GPIO.LOW if self.active_high else GPIO.HIGH
        GPIO.output(self.pin, off_state)

    async def activate(self, duration: Optional[float] = None) -> None:
        """Activate the lock for at most ``duration`` seconds."""
        if self._active:
            raise RuntimeError("Lock is already active")
        dur = duration if duration is not None else self.max_activation_time
        if dur > self.max_activation_time:
            raise ValueError("Activation duration exceeds maximum")
        self._active = True
        on_state = GPIO.HIGH if self.active_high else GPIO.LOW
        off_state = GPIO.LOW if self.active_high else GPIO.HIGH
        GPIO.output(self.pin, on_state)
        self.logger.info("Lock activated for %.2fs", dur)
        self._activation_task = asyncio.current_task()
        try:
            await asyncio.sleep(dur)
        except asyncio.CancelledError:
            raise
        finally:
            if self._active:
                GPIO.output(self.pin, off_state)
                self._active = False
                self.logger.info("Lock deactivated")
            self._activation_task = None

    async def deactivate(self) -> None:
        """Immediately deactivate the lock."""
        if not self._active:
            return
        off_state = GPIO.LOW if self.active_high else GPIO.HIGH
        GPIO.output(self.pin, off_state)
        self._active = False
        self.logger.info("Lock deactivated by request")
        # cancel running activation task
        if self._activation_task:
            self._activation_task.cancel()
            self._activation_task = None

    async def cleanup(self) -> None:
        """Clean up GPIO resources."""
        await self.deactivate()
        GPIO.cleanup(self.pin)