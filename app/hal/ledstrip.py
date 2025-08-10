"""WS2815 LED strip controller.

This class wraps the ``rpi_ws281x`` library to control an addressable
LED strip. For development on non‑Raspberry hardware, it falls back
to no‑op implementations and logs errors. A few convenience methods
are provided for common game animations: idle breathing, rolling
marquee and win burst. More elaborate effects can be implemented
using the underlying API.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Optional

import os

try:
    from rpi_ws281x import PixelStrip, Color  # type: ignore
except ImportError:
    PixelStrip = None  # type: ignore
    Color = None  # type: ignore

from .io_map import STRIP_PIN


class LEDStrip:
    """Manage a WS2815 LED strip using rpi_ws281x."""

    def __init__(self, num_pixels: int = 60, pin: int = STRIP_PIN, freq_hz: int = 800_000, dma: int = 10, brightness: float = 0.5) -> None:
        self.num_pixels = num_pixels
        self.pin = pin
        self.freq_hz = freq_hz
        self.dma = dma
        self.brightness = max(0.0, min(1.0, brightness))
        self._strip: Optional[PixelStrip] = None  # type: ignore
        self._animation_task: Optional[asyncio.Task] = None
        self._started = False
        self.logger = logging.getLogger(f"{__name__}.{self.__class__.__name__}")
        if not self.logger.handlers:
            handler = logging.StreamHandler()
            self.logger.addHandler(handler)
            self.logger.setLevel(logging.INFO)

    async def start(self) -> None:
        """Initialise the LED strip hardware."""
        if self._started:
            return
        if PixelStrip is None or Color is None:
            self.logger.error("rpi_ws281x library missing; LED strip disabled")
            return
        # check privileges (needs root to access /dev/mem)
        try:
            if hasattr(os, "geteuid") and os.geteuid() != 0:
                raise RuntimeError("LED strip requires root privileges")
        except AttributeError:
            pass
        brightness_value = int(self.brightness * 255)
        self._strip = PixelStrip(
            self.num_pixels,
            self.pin,
            freq_hz=self.freq_hz,
            dma=self.dma,
            invert=False,
            brightness=brightness_value,
            channel=0,
        )  # type: ignore
        self._strip.begin()  # type: ignore
        # turn off all pixels
        for i in range(self.num_pixels):
            self._strip.setPixelColor(i, Color(0, 0, 0))  # type: ignore
        self._strip.show()  # type: ignore
        self._started = True
        self.logger.info("LED strip initialised (%d pixels)", self.num_pixels)

    async def _set_all(self, color: tuple[int, int, int]) -> None:
        if not self._started or not self._strip or Color is None:
            return
        c = Color(*color)  # type: ignore
        for i in range(self.num_pixels):
            self._strip.setPixelColor(i, c)  # type: ignore
        self._strip.show()  # type: ignore

    async def effect_idle(self) -> None:
        """Animate a slow breathing effect when waiting for a tag."""
        if not self._started:
            return
        # cancel any existing animation
        await self._cancel_animation()
        async def _breathing() -> None:
            while True:
                # ramp brightness up and down
                for i in range(0, 256, 5):
                    b = int(i * self.brightness)
                    await self._set_all((0, 0, b))
                    await asyncio.sleep(0.01)
                for i in range(255, -1, -5):
                    b = int(i * self.brightness)
                    await self._set_all((0, 0, b))
                    await asyncio.sleep(0.01)
        self._animation_task = asyncio.create_task(_breathing())

    async def effect_rolling(self) -> None:
        """Animate a fast marquee effect during rolling."""
        if not self._started:
            return
        await self._cancel_animation()
        async def _marquee() -> None:
            idx = 0
            while True:
                for i in range(self.num_pixels):
                    if (i + idx) % 10 == 0:
                        await self._set_pixel(i, (0, 50, 0))
                    else:
                        await self._set_pixel(i, (0, 0, 0))
                if self._strip:
                    self._strip.show()  # type: ignore
                idx = (idx + 1) % 10
                await asyncio.sleep(0.05)
        self._animation_task = asyncio.create_task(_marquee())

    async def effect_win(self) -> None:
        """Flash green on victory."""
        if not self._started:
            return
        await self._cancel_animation()
        await self._set_all((0, 255, 0))
        await asyncio.sleep(0.5)
        await self._set_all((0, 0, 0))

    async def effect_defeat(self) -> None:
        """Flash red on defeat."""
        if not self._started:
            return
        await self._cancel_animation()
        await self._set_all((255, 0, 0))
        await asyncio.sleep(0.5)
        await self._set_all((0, 0, 0))

    async def _set_pixel(self, idx: int, color: tuple[int, int, int]) -> None:
        if not self._started or not self._strip or Color is None:
            return
        c = Color(*color)  # type: ignore
        self._strip.setPixelColor(idx, c)  # type: ignore

    async def _cancel_animation(self) -> None:
        if self._animation_task and not self._animation_task.done():
            self._animation_task.cancel()
            try:
                await self._animation_task
            except asyncio.CancelledError:
                pass
        self._animation_task = None

    async def cleanup(self) -> None:
        """Stop animations and release resources."""
        await self._cancel_animation()
        if self._started and self._strip:
            await self._set_all((0, 0, 0))
            self._strip.show()  # type: ignore
            self._strip = None  # type: ignore
        self._started = False