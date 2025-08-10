"""Random number generation utilities for the slot machine.

The slot machine uses pseudo‑random generation to pick symbols on
each reel. This module defines a coroutine that simulates a spin of
the reels, optionally respecting locks set by the player. The
implementation uses Python's ``random`` module seeded from system
entropy. Locks are specified as zero‑based indices into the reels.
"""

from __future__ import annotations

import asyncio
import random
from typing import Iterable, List, Optional, Set


async def spin_reels(cfg, locks: Optional[Iterable[int]] = None, previous: Optional[List[str]] = None) -> List[str]:
    """Simulate spinning the reels and return a list of symbols.

    The length of the returned list corresponds to the number of reels
    defined in the configuration (five by default). If ``locks`` is
    provided it should contain zero‑based indices of reels that
    should retain their previous symbol. When locks are present and
    ``previous`` is not provided, locked reels will reuse the most
    recent result stored by the caller (typically the GameEngine).

    A short sleep is performed to emulate the spinning duration
    according to ``cfg.game.spin_ms``. Without awaiting this coroutine
    the animation provided by the LED strip may not have time to
    complete.

    Args:
        cfg: Loaded configuration object with ``game.symbols`` and
            ``game.spin_ms`` fields.
        locks: Optional iterable of zero‑based reel indices to lock.
        previous: Optional list of symbols from the previous spin; used
            when locks are applied.

    Returns:
        A list of symbols corresponding to the final positions of each
        reel after the spin.
    """
    symbols = cfg.game.symbols
    num_reels = 5
    lock_set: Set[int] = set(int(i) for i in locks) if locks else set()
    # Respect previous values for locked reels
    reels: List[str] = []
    for idx in range(num_reels):
        if idx in lock_set and previous:
            reels.append(previous[idx])
        else:
            reels.append(random.choice(symbols))
    # sleep for the spin duration in seconds
    await asyncio.sleep(cfg.game.spin_ms / 1000.0)
    return reels