"""Configuration loader for BlogWatcher."""

from __future__ import annotations

import os
import yaml
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class FeedConfig:
    url: str
    name: str = ""
    tags: list[str] = field(default_factory=list)


@dataclass
class TelegramConfig:
    enabled: bool = False
    bot_token: str = ""
    chat_id: str = ""


@dataclass
class DiscordConfig:
    enabled: bool = False
    webhook_url: str = ""


@dataclass
class DeliveryConfig:
    telegram: TelegramConfig = field(default_factory=TelegramConfig)
    discord: DiscordConfig = field(default_factory=DiscordConfig)


@dataclass
class MiMoConfig:
    api_url: str = "https://opengateway.gitlawb.com/v1/xiaomi-mimo"
    model: str = "xiaomi-mimo"
    max_tokens: int = 512
    temperature: float = 0.3


@dataclass
class WatcherConfig:
    feeds: list[FeedConfig] = field(default_factory=list)
    delivery: DeliveryConfig = field(default_factory=DeliveryConfig)
    mimo: MiMoConfig = field(default_factory=MiMoConfig)
    db_path: str = "blogwatcher.db"
    interval: int = 300


def _expand_env(value: str) -> str:
    """Expand ${VAR} references in strings."""
    if isinstance(value, str) and "${" in value:
        for key, val in os.environ.items():
            value = value.replace(f"${{{key}}}", val)
    return value


def _expand_dict(d: dict[str, Any]) -> dict[str, Any]:
    """Recursively expand environment variables in dict values."""
    result = {}
    for k, v in d.items():
        if isinstance(v, dict):
            result[k] = _expand_dict(v)
        elif isinstance(v, str):
            result[k] = _expand_env(v)
        elif isinstance(v, list):
            result[k] = [_expand_env(i) if isinstance(i, str) else i for i in v]
        else:
            result[k] = v
    return result


def load_config(path: str | Path, interval: int = 300, db_path: str | None = None) -> WatcherConfig:
    """Load configuration from a YAML file."""
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Config file not found: {path}")

    with open(path) as f:
        raw = yaml.safe_load(f) or {}

    raw = _expand_dict(raw)

    feeds = [FeedConfig(**fd) for fd in raw.get("feeds", [])]

    delivery_raw = raw.get("delivery", {})
    telegram_cfg = TelegramConfig(**delivery_raw.get("telegram", {}))
    discord_cfg = DiscordConfig(**delivery_raw.get("discord", {}))
    delivery = DeliveryConfig(telegram=telegram_cfg, discord=discord_cfg)

    mimo_raw = raw.get("mimo", {})
    mimo = MiMoConfig(**mimo_raw) if mimo_raw else MiMoConfig()

    return WatcherConfig(
        feeds=feeds,
        delivery=delivery,
        mimo=mimo,
        db_path=db_path or raw.get("db_path", "blogwatcher.db"),
        interval=interval,
    )
