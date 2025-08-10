"""Configuration loader for the slot machine backend.

The configuration is defined in a YAML file (``config.yaml``) and is
converted into strongly typed dataclasses. Environment variables may
override individual settings by defining variables of the form
``SLOTMACHINE__SECTION__KEY``. For example, to override the bet amount
set in the YAML file one can export ``SLOTMACHINE__GAME__BET_AMOUNT=100``.
Nested sections are separated by double underscores. Values are
automatically cast to the appropriate type.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any, Dict, List
import yaml


@dataclass
class ServerConfig:
    host: str = "0.0.0.0"
    port: int = 8080


@dataclass
class CreditTimeouts:
    connect: float = 0.5
    read: float = 1.5


@dataclass
class CreditAPIConfig:
    base_url: str = "http://localhost:5000"
    api_key: str | None = None
    timeouts: CreditTimeouts = field(default_factory=CreditTimeouts)
    retries: int = 3
    mode: str = "strict"  # "strict" or "tolerant"
    offline_quota: int = 0


@dataclass
class GameConfig:
    bet_amount: int = 50
    spin_ms: int = 3500
    allow_lock_after_first_loss: bool = True
    max_locked_reels: int = 3
    symbols: List[str] = field(default_factory=lambda: ["🍒", "🔔", "7️⃣", "🍋", "⭐️"])


@dataclass
class Config:
    server: ServerConfig = field(default_factory=ServerConfig)
    credit_api: CreditAPIConfig = field(default_factory=CreditAPIConfig)
    game: GameConfig = field(default_factory=GameConfig)


def _apply_overrides(data: Dict[str, Any], prefix: str = "SLOTMACHINE") -> None:
    """Override configuration values with environment variables.

    Environment variables are expected in the form
    ``PREFIX__SECTION__KEY=value``. The section names correspond to
    top‑level keys in the configuration (e.g. ``SERVER``, ``GAME``).
    Nested keys are separated by double underscores. Types are
    inferred from the original YAML values.

    Args:
        data: The configuration dictionary loaded from YAML.
        prefix: The prefix for environment variables (defaults to
            ``SLOTMACHINE``).
    """
    for env_key, env_val in os.environ.items():
        if not env_key.startswith(prefix + "__"):
            continue
        # strip prefix and split by '__'
        path = env_key[len(prefix) + 2 :].split("__")
        # navigate to the correct section
        cursor = data
        for part in path[:-1]:
            key = part.lower()
            if key not in cursor or not isinstance(cursor[key], dict):
                cursor[key] = {}
            cursor = cursor[key]
        final_key = path[-1].lower()
        # attempt to cast env_val to int/float/bool if possible
        def cast(val: str) -> Any:
            if val.lower() in {"true", "false"}:
                return val.lower() == "true"
            try:
                if "." in val:
                    return float(val)
                return int(val)
            except ValueError:
                return val
        cursor[final_key] = cast(env_val)


def load_config(path: str) -> Config:
    """Load the configuration file and return a :class:`Config` object.

    The function reads the YAML file at ``path`` and applies any
    environment variable overrides. It then instantiates dataclasses to
    provide structured access to configuration values.

    Args:
        path: Path to the YAML configuration file.

    Returns:
        A :class:`Config` instance populated with values from the file
        and environment variables.
    """
    with open(path, "r", encoding="utf-8") as f:
        raw = yaml.safe_load(f) or {}
    if not isinstance(raw, dict):
        raise ValueError("Configuration YAML must define a mapping at the root")
    # normalise keys to lowercase for environment override matching
    raw = {k.lower(): v for k, v in raw.items()}
    # apply env overrides
    _apply_overrides(raw)
    # build dataclasses recursively
    server_data = raw.get("server", {})
    credit_data = raw.get("credit_api", {})
    game_data = raw.get("game", {})
    # populate nested dataclasses
    server = ServerConfig(
        host=server_data.get("host", "0.0.0.0"),
        port=int(server_data.get("port", 8080)),
    )
    # credit timeouts
    timeouts_data = credit_data.get("timeouts", {})
    timeouts = CreditTimeouts(
        connect=float(timeouts_data.get("connect", 0.5)),
        read=float(timeouts_data.get("read", 1.5)),
    )
    credit = CreditAPIConfig(
        base_url=str(credit_data.get("base_url", "http://localhost:5000")),
        api_key=credit_data.get("api_key"),
        timeouts=timeouts,
        retries=int(credit_data.get("retries", 3)),
        mode=str(credit_data.get("mode", "strict")),
        offline_quota=int(credit_data.get("offline_quota", 0)),
    )
    game = GameConfig(
        bet_amount=int(game_data.get("bet_amount", 50)),
        spin_ms=int(game_data.get("spin_ms", 3500)),
        allow_lock_after_first_loss=bool(game_data.get("allow_lock_after_first_loss", True)),
        max_locked_reels=int(game_data.get("max_locked_reels", 3)),
        symbols=list(game_data.get("symbols", ["🍒", "🔔", "7️⃣", "🍋", "⭐️"])),
    )
    return Config(server=server, credit_api=credit, game=game)