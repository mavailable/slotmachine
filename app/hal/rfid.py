"""RFID reader wrapper for the MFRC522 module.

This implementation adapts the reference project and provides
callbacks for when a tag is presented and when it is removed. It
polls the reader in a separate asyncio task and applies a simple
debounce to avoid repeated notifications.
"""

from __future__ import annotations

import asyncio
import logging
import time
from typing import Callable, Optional, Union, Awaitable

try:
    import RPi.GPIO as GPIO  # type: ignore
except ImportError:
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
        def output(self, pin: int, state: int) -> None:
            pass
        def cleanup(self, pins=None) -> None:
            pass
    GPIO = _DummyGPIO()  # type: ignore

try:
    from mfrc522 import SimpleMFRC522  # type: ignore
except ImportError:
    SimpleMFRC522 = None  # type: ignore

from .io_map import SPI_SCLK, SPI_MOSI, SPI_MISO, SPI_CS, RFID_RST


class RFIDReader:
    """Asynchronous MFRC522 reader with debounce and tag gone detection."""

    def __init__(self, on_tag_present: Optional[Callable[[str], Union[None, Awaitable[None]]]] = None, on_tag_gone: Optional[Callable[[str], Union[None, Awaitable[None]]]] = None, debounce_time: float = 0.2) -> None:
        self.on_tag_present = on_tag_present
        self.on_tag_gone = on_tag_gone
        self.debounce_time = debounce_time
        self._reader: Optional[SimpleMFRC522] = None
        self._running: bool = False
        self._task: Optional[asyncio.Task] = None
        # internal state
        self._last_uid: Optional[str] = None
        self._last_seen: float = 0.0
        self.logger = logging.getLogger(f"{__name__}.{self.__class__.__name__}")
        if not self.logger.handlers:
            handler = logging.StreamHandler()
            self.logger.addHandler(handler)
            self.logger.setLevel(logging.INFO)

    async def start(self) -> None:
        """Start the RFID polling loop."""
        if self._running:
            raise RuntimeError("RFID reader already running")
        if SimpleMFRC522 is None:
            self.logger.error("mfrc522 library missing; RFID reader disabled")
            return
        # initialise reader
        try:
            self._reader = SimpleMFRC522()  # type: ignore
        except Exception as exc:
            self.logger.error("Failed to initialise RFID reader: %s", exc)
            return
        self._running = True
        self._task = asyncio.create_task(self._poll_loop())
        try:
            await self._task
        except asyncio.CancelledError:
            pass
        finally:
            self._task = None
            self._running = False
            # cleanup does not clean up GPIO globally as other modules may still use them
            if self._reader is not None:
                try:
                    spi = getattr(self._reader, "spi", None)
                    if spi:
                        spi.close()  # type: ignore
                except Exception:
                    pass
                self._reader = None

    async def stop(self) -> None:
        """Stop polling and release the reader."""
        if not self._running:
            return
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass

    async def _poll_loop(self) -> None:
        assert self._reader is not None
        while self._running:
            try:
                # non-blocking read; returns uid or None
                uid = self._reader.read_id_no_block()  # type: ignore[attr-defined]
            except Exception as exc:
                self.logger.error("RFID read error: %s", exc)
                uid = None
            now = time.monotonic()
            if uid:
                uid_hex = format(uid, "x")
                if uid_hex != self._last_uid:
                    # new tag detected
                    self._last_uid = uid_hex
                    self._last_seen = now
                    if self.on_tag_present:
                        try:
                            result = self.on_tag_present(uid_hex)
                            if asyncio.iscoroutine(result):
                                await result
                        except Exception as exc:
                            self.logger.error("Error in tag present callback: %s", exc)
                else:
                    # update last seen timestamp
                    self._last_seen = now
            else:
                # no tag read
                if self._last_uid and (now - self._last_seen) > self.debounce_time:
                    # tag gone
                    uid_hex = self._last_uid
                    self._last_uid = None
                    if self.on_tag_gone and uid_hex:
                        try:
                            result = self.on_tag_gone(uid_hex)
                            if asyncio.iscoroutine(result):
                                await result
                        except Exception as exc:
                            self.logger.error("Error in tag gone callback: %s", exc)
            await asyncio.sleep(0.1)