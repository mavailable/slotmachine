"""Hardware abstraction layer (HAL) package.

The HAL encapsulates all physical I/O interactions for the slot machine.
It provides asynchronous wrappers around the GPIO‑based drivers from
the reference project while exposing a unified interface to the game
engine. The public entry point is :class:`HAL` defined in
``hal.py``; individual hardware modules such as buttons, LEDs,
lock, RFID reader and LED strip live in separate files and mirror
the behaviour of their counterparts from the reference repository.

A mock implementation is provided in :mod:`mock_hal` for running the
game engine locally without hardware.
"""

from .hal import HAL  # noqa: F401