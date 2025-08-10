"""Data models and enumerations used by the game engine.

This module defines the possible states of the game and simple
structures for representing the session context. The state machine
resides in :mod:`engine` but relies on these enumerations to
communicate state to the frontend.
"""

from __future__ import annotations

from enum import Enum
from dataclasses import dataclass, field
from typing import List, Set, Optional


class State(Enum):
    """Finite state machine states for the slot machine game."""

    WAITING_TAG = "waiting_tag"
    WAITING_START = "waiting_start"
    ROLLING = "rolling"


@dataclass
class Session:
    """Represents the session context of a tagged player.

    When a player badges in via RFID a new session is created. It
    persists until the tag is removed (TagGone) and tracks the
    current credit, whether a first loss has occurred, and which reels
    are locked by the player.
    """

    uid: str
    credit: int = 0
    first_loss: bool = False
    locks: Set[int] = field(default_factory=set)

    def reset_locks(self) -> None:
        """Clear all locked reels."""
        self.locks.clear()