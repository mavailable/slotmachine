#!/usr/bin/env python3
"""Simple hardware test script for the slot machine.

This script exercises the GPIO based components individually. It is
intended to run on a Raspberry Pi with the hardware connected. The
tests will turn LEDs on and off, pulse the lock, start the LED strip
animation and listen for button presses and RFID tags. Press Ctrl+C
to stop the script. When run on non‑RPi hardware the script will log
errors but not raise exceptions.
"""

import asyncio
import signal
from typing import Optional

from app.config.config import load_config
from app.hal.hal import HAL


async def main() -> None:
    cfg = load_config("config.yaml")
    hal = HAL(cfg)
    stop_event = asyncio.Event()

    def on_signal() -> None:
        stop_event.set()

    loop = asyncio.get_event_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, on_signal)
        except NotImplementedError:
            pass

    # assign simple callbacks for demonstration
    hal.on_button_start = lambda: print("Start button pressed")
    hal.on_button_lock = lambda idx: print(f"Lock button {idx+1} pressed")
    hal.on_tag_present = lambda uid: print(f"RFID tag present: {uid}")
    hal.on_tag_gone = lambda uid: print(f"RFID tag gone: {uid}")

    # start hardware tasks
    asyncio.create_task(hal.start())

    # blink LEDs
    print("Turning on LEDs...")
    await hal.leds.turn_on()
    await asyncio.sleep(1)
    print("Turning off LEDs...")
    await hal.leds.turn_off()

    # pulse lock
    try:
        print("Pulsing lock...")
        await hal.lock.activate()
    except Exception as exc:
        print(f"Lock activation failed: {exc}")

    # show idle animation
    print("Starting LED strip idle effect...")
    await hal.strip_effect_idle()

    print("Waiting for button presses or RFID scans. Press Ctrl+C to exit.")
    try:
        await stop_event.wait()
    finally:
        print("Cleaning up hardware...")
        await hal.leds.turn_off()
        await hal.strip.cleanup()
        await hal.lock.deactivate()
        # stopping buttons/RFID is handled by cancellation when script exits


if __name__ == "__main__":
    asyncio.run(main())