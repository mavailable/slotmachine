"""Driver for six 12 V LEDs controlled via MOSFETs.

This class mirrors the implementation from the reference project but is
repackaged for use in the HAL. It exposes asynchronous methods to
turn individual LEDs on or off and to clean up the GPIO state on
shutdown. The default pin assignments come from ``io_map.py``.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Iterable, List, Optional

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

from .io_map import LED_PINS


class LEDs:
    """Control up to six LEDs via GPIO outputs.

    Args:
        pins: Optional list of BCM pin numbers. Defaults to ``LED_PINS``.
        initial_state: If True, LEDs are lit on initialisation (logical
            behaviour depends on ``active_low``).
        active_low: If True, a LOW output turns the LED on (default for
            the reference hardware). If False, HIGH turns on the LED.
    """

    def __init__(self, pins: Optional[List[int]] = None, initial_state: bool = False, active_low: bool = True) -> None:
        self.pins: List[int] = pins if pins is not None else list(LED_PINS)
        if len(self.pins) != 6:
            raise ValueError("LEDs requires exactly six pins")
        self.initial_state = initial_state
        self.active_low = active_low
        self.logger = logging.getLogger(f"{__name__}.{self.__class__.__name__}")
        if not self.logger.handlers:
            handler = logging.StreamHandler()
            self.logger.addHandler(handler)
            self.logger.setLevel(logging.INFO)
        # setup GPIO
        GPIO.setwarnings(False)
        GPIO.setmode(GPIO.BCM)
        for pin in self.pins:
            GPIO.setup(pin, GPIO.OUT)
        # apply initial state
        off_state = GPIO.HIGH if self.active_low else GPIO.LOW
        on_state = GPIO.LOW if self.active_low else GPIO.HIGH
        initial_pin_state = on_state if self.initial_state else off_state
        for pin in self.pins:
            GPIO.output(pin, initial_pin_state)

    async def turn_on(self, indices: Optional[Iterable[int]] = None) -> None:
        """Asynchronously turn on one or more LEDs."""
        if indices is None:
            target = range(len(self.pins))
        else:
            target = list(indices)
        on_state = GPIO.LOW if self.active_low else GPIO.HIGH
        for idx in target:
            pin = self.pins[idx]
            GPIO.output(pin, on_state)
        await asyncio.sleep(0)

    async def turn_off(self, indices: Optional[Iterable[int]] = None) -> None:
        """Asynchronously turn off one or more LEDs."""
        if indices is None:
            target = range(len(self.pins))
        else:
            target = list(indices)
        off_state = GPIO.HIGH if self.active_low else GPIO.LOW
        for idx in target:
            pin = self.pins[idx]
            GPIO.output(pin, off_state)
        await asyncio.sleep(0)

    async def blink(self, pattern: List[float], count: int = 3) -> None:
        """Blink all LEDs according to a time pattern.

        Args:
            pattern: A list of durations in seconds. Even indices
                represent on durations and odd indices off durations.
            count: Number of times to repeat the pattern.
        """
        for _ in range(count):
            for i, dur in enumerate(pattern):
                if i % 2 == 0:
                    await self.turn_on()
                else:
                    await self.turn_off()
                await asyncio.sleep(dur)

    async def cleanup(self) -> None:
        """Reset pins and release resources."""
        GPIO.cleanup(self.pins)