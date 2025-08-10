"""Core game engine implementing the slot machine state machine.

This module ties together the hardware abstraction layer, the credit
client and the WebSocket manager. It reacts to events coming from
either the WebSocket (frontend input) or the HAL (RFID and physical
buttons) and manages the progression of a player's session. The
engine maintains a simple state machine with three states:

- ``WAITING_TAG``: no player is present; the system waits for an RFID
  badge. The LED strip remains in an idle animation and all buttons
  are disabled.
- ``WAITING_START``: a player has badged in and credit information
  has been fetched. The player may press the physical Start button or
  Space on the keyboard to initiate a spin. After the first loss the
  player may lock up to ``max_locked_reels`` reels before spinning.
- ``ROLLING``: a spin is in progress. Locks are applied and reels are
  determined by the random generator. At the end of the spin the
  result is evaluated against the payout table and the player's
  credit is debited/credited accordingly.

The engine broadcasts JSON messages to all connected WebSocket
clients to keep the UI in sync. See ``ws.py`` for the broadcasting
implementation and ``payouts.py`` for the payout evaluation.
"""

from __future__ import annotations

import asyncio
import uuid
import time
from typing import Optional, List

from .rng import spin_reels
from .payouts import evaluate
from .models import State, Session


class GameEngine:
    """Game state machine for the slot machine.

    Args:
        cfg: Loaded configuration object.
        hal: Hardware abstraction layer instance.
        ws: WebSocket manager for broadcasting messages.
    """

    def __init__(self, cfg, hal, ws) -> None:
        self.cfg = cfg
        self.hal = hal
        self.ws = ws
        self.state: State = State.WAITING_TAG
        self.session: Optional[Session] = None
        # last reels result for locking; initialised empty
        self._last_reels: List[str] = []
        # register callbacks from the HAL
        self.hal.on_tag_present = self.handle_tag_present
        self.hal.on_tag_gone = self.handle_tag_gone
        self.hal.on_button_start = self.handle_start
        self.hal.on_button_lock = self.handle_lock
        # start hardware tasks
        asyncio.create_task(self.hal.start())

    async def on_client_connected(self, ws) -> None:
        """Send initial messages when a new client connects."""
        await self.ws.broadcast({"t": "version", "backend": "1.0.0", "protocol": 1})
        await self.push_state()

    async def push_state(self) -> None:
        """Broadcast the current state and credit to clients."""
        await self.ws.broadcast({"t": "state", "state": self.state.value})
        if self.session:
            await self.ws.broadcast({"t": "credit", "value": self.session.credit})

    async def on_ws_message(self, msg: dict) -> None:
        """Handle incoming WebSocket messages from the frontend."""
        t = msg.get("t")
        if t == "start_pressed":
            await self.handle_start()
        elif t == "lock_reel":
            reel = msg.get("reel")
            try:
                idx = int(reel) - 1  # convert 1-based to 0-based
            except (TypeError, ValueError):
                return
            await self.handle_lock(idx)
        elif t == "dev_reset":
            await self.reset()

    async def handle_tag_present(self, uid: str) -> None:
        """Called by the HAL when a badge is presented."""
        # ignore if another session is active
        if self.session:
            return
        # fetch credit from API
        credit = await self.hal.credit_client.get(uid)
        self.session = Session(uid=uid, credit=credit)
        self.state = State.WAITING_START
        # idle strip effect stops and idle pattern will be changed by HAL
        await self.push_state()

    async def handle_tag_gone(self, uid: str) -> None:
        """Called by the HAL when a badge is removed."""
        # only reset if current session matches uid
        if not self.session or self.session.uid != uid:
            return
        # reset session and state
        self.session = None
        self.state = State.WAITING_TAG
        self._last_reels = []
        await self.hal.reset_feedback()
        await self.push_state()

    async def handle_start(self) -> None:
        """Handle the start of a spin from either keyboard or physical button."""
        if self.state != State.WAITING_START or not self.session:
            return
        bet = self.cfg.game.bet_amount
        tx = str(uuid.uuid4())
        ok = await self.hal.credit_client.debit(self.session.uid, bet, tx)
        if not ok:
            # send error message
            await self.ws.broadcast({"t": "error", "code": "INSUFFICIENT_CREDIT", "message": "Crédit insuffisant"})
            return
        # update credit locally
        self.session.credit -= bet
        self.state = State.ROLLING
        await self.push_state()
        # start rolling effect on LED strip
        await self.hal.strip_effect_rolling()
        # spin reels with locks
        locks = self.session.locks if self.session.first_loss else set()
        reels = await spin_reels(self.cfg, locks=locks, previous=self._last_reels)
        self._last_reels = reels
        await self.ws.broadcast({"t": "spin_update", "reels": reels})
        # evaluate win
        win, pattern = evaluate(reels, self.cfg, payouts_path=self.hal.payouts_path)
        await self.ws.broadcast({"t": "spin_result", "win": win, "pattern": pattern or ""})
        if win > 0:
            # credit winnings
            txc = str(uuid.uuid4())
            await self.hal.credit_client.credit(self.session.uid, win, txc)
            self.session.credit += win
            await self.hal.victory_feedback()
        else:
            # mark first loss and show defeat feedback
            self.session.first_loss = True
            await self.hal.defeat_feedback()
        # unlock all reels after spin regardless of win/loss
        self.session.locks.clear()
        # transition back to waiting start
        self.state = State.WAITING_START
        await self.push_state()

    async def handle_lock(self, idx: int) -> None:
        """Toggle locking of a reel when the player presses a lock button."""
        if self.state != State.WAITING_START or not self.session:
            return
        # only allow locking after first loss
        if not self.session.first_loss or not self.cfg.game.allow_lock_after_first_loss:
            return
        # enforce maximum number of locked reels
        if idx in self.session.locks:
            self.session.locks.remove(idx)
        else:
            if len(self.session.locks) >= self.cfg.game.max_locked_reels:
                return
            self.session.locks.add(idx)
        # update UI via credit message (locks are client side visual only)
        await self.ws.broadcast({"t": "locks", "value": sorted(list(self.session.locks))})

    async def reset(self) -> None:
        """Development reset hook to clear state and hardware."""
        self.session = None
        self.state = State.WAITING_TAG
        self._last_reels = []
        await self.hal.reset_feedback()
        await self.push_state()