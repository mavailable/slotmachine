"""Tests for the credit client with strict and tolerant modes."""

import asyncio

import pytest

from app.config.config import Config, CreditAPIConfig, CreditTimeouts
from app.game.credit_client import CreditClient


class DummyResp:
    def __init__(self, status_code: int, data: dict):
        self.status_code = status_code
        self._data = data
    def json(self):
        return self._data


@pytest.mark.asyncio
async def test_strict_mode(monkeypatch):
    """In strict mode a failed request should return errors."""
    cfg = Config(credit_api=CreditAPIConfig(
        base_url="http://localhost:9999",
        api_key=None,
        timeouts=CreditTimeouts(connect=0.1, read=0.1),
        retries=1,
        mode="strict",
        offline_quota=0,
    ))
    client = CreditClient(cfg.credit_api)
    # simulate failure by patching _request to always return None
    monkeypatch.setattr(client, "_request", lambda method, path, json=None: None)
    bal = await client.get("uid")
    assert bal == 0
    ok = await client.debit("uid", 50)
    assert not ok
    ok2 = await client.credit("uid", 20)
    assert not ok2


@pytest.mark.asyncio
async def test_tolerant_mode(monkeypatch):
    """In tolerant mode with offline quota the client should accept debits."""
    cfg = Config(credit_api=CreditAPIConfig(
        base_url="http://localhost:9999",
        api_key=None,
        timeouts=CreditTimeouts(connect=0.1, read=0.1),
        retries=1,
        mode="tolerant",
        offline_quota=100,
    ))
    client = CreditClient(cfg.credit_api)
    monkeypatch.setattr(client, "_request", lambda method, path, json=None: None)
    # debit 50 within quota
    ok = await client.debit("uid", 50)
    assert ok
    # debit 60 exceeds remaining quota (50 left)
    ok2 = await client.debit("uid", 60)
    assert not ok2
    # credit should always succeed offline
    ok3 = await client.credit("uid", 20)
    assert ok3