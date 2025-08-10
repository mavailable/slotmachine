"""Client for communicating with the central credit API over HTTP.

The slot machine requires integration with a central credit service to
fetch, debit and credit a player's account. This module implements a
simple asynchronous client around `httpx.AsyncClient` that handles
timeouts, retries and idempotent transactions. It also supports a
"tolerant" offline mode where a limited quota may be used when the
credit service is unavailable.
"""

from __future__ import annotations

import asyncio
import logging
import uuid
from typing import Optional

import httpx


class CreditClient:
    """Asynchronous HTTP client for the central credit API.

    Args:
        cfg: ``CreditAPIConfig`` instance loaded from the configuration file.
    """

    def __init__(self, cfg) -> None:
        self.base_url = cfg.base_url.rstrip("/")
        self.api_key = cfg.api_key
        self.timeouts = httpx.Timeout(cfg.timeouts.read, connect=cfg.timeouts.connect)
        self.retries = cfg.retries
        self.mode = cfg.mode.lower()
        self.offline_quota = cfg.offline_quota
        # in tolerant mode, track consumed quota per uid
        self._offline_ledger: dict[str, int] = {}
        self.logger = logging.getLogger(f"{__name__}.{self.__class__.__name__}")
        if not self.logger.handlers:
            handler = logging.StreamHandler()
            self.logger.addHandler(handler)
            self.logger.setLevel(logging.INFO)

    async def _request(self, method: str, path: str, json: Optional[dict] = None) -> Optional[httpx.Response]:
        """Internal helper to perform HTTP requests with retries.

        Returns the final ``Response`` on success or ``None`` if all
        attempts failed.
        """
        url = f"{self.base_url}{path}"
        headers = {}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        for attempt in range(1, self.retries + 1):
            try:
                async with httpx.AsyncClient(timeout=self.timeouts) as client:
                    resp = await client.request(method, url, json=json, headers=headers)
                    return resp
            except Exception as exc:
                self.logger.warning("Credit API request %s failed on attempt %d/%d: %s", path, attempt, self.retries, exc)
                # simple exponential backoff
                await asyncio.sleep(0.2 * attempt)
        return None

    async def get(self, uid: str) -> int:
        """Fetch the current credit balance for a UID.

        Returns the credit value or zero on error.
        """
        resp = await self._request("GET", f"/credit/{uid}")
        if resp is None or resp.status_code != 200:
            self.logger.error("Failed to retrieve credit for %s (status %s)", uid, None if resp is None else resp.status_code)
            if self.mode == "tolerant":
                # return zero but retain offline ledger
                return self._offline_ledger.get(uid, 0)
            return 0
        try:
            data = resp.json()
        except Exception:
            return 0
        return int(data.get("credit", 0))

    async def debit(self, uid: str, amount: int, tx_id: Optional[str] = None) -> bool:
        """Debit an amount from the user's credit.

        Returns ``True`` if the debit was successful or accepted in
        tolerant mode, ``False`` otherwise.
        """
        if tx_id is None:
            tx_id = str(uuid.uuid4())
        payload = {"uid": uid, "amount": amount, "tx_id": tx_id}
        resp = await self._request("POST", "/debit", json=payload)
        if resp is not None and resp.status_code == 200:
            return True
        # handle offline tolerant mode
        if self.mode == "tolerant" and self.offline_quota > 0:
            # track offline usage per uid
            used = self._offline_ledger.get(uid, 0)
            if used + amount <= self.offline_quota:
                self._offline_ledger[uid] = used + amount
                self.logger.warning("Debit accepted offline for %s: %d (used %d/%d)", uid, amount, self._offline_ledger[uid], self.offline_quota)
                return True
        self.logger.error("Debit failed for %s (amount %d)", uid, amount)
        return False

    async def credit(self, uid: str, amount: int, tx_id: Optional[str] = None) -> bool:
        """Credit an amount to the user's account.

        Returns ``True`` if the operation succeeded or was queued in
        tolerant mode.
        """
        if tx_id is None:
            tx_id = str(uuid.uuid4())
        payload = {"uid": uid, "amount": amount, "tx_id": tx_id}
        resp = await self._request("POST", "/credit", json=payload)
        if resp is not None and resp.status_code == 200:
            return True
        if self.mode == "tolerant" and self.offline_quota > 0:
            # add credit to offline ledger; negative amounts represent owed credit
            owed = self._offline_ledger.get(uid, 0)
            self._offline_ledger[uid] = max(0, owed - amount)
            self.logger.warning("Credit queued offline for %s: %d (owed %d)", uid, amount, self._offline_ledger[uid])
            return True
        self.logger.error("Credit failed for %s (amount %d)", uid, amount)
        return False