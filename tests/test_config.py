"""Tests for BlogWatcher config module."""

import os
import tempfile
import pytest

from blogwatcher.config import load_config


@pytest.fixture
def config_file(tmp_path):
    """Create a temporary config file."""
    content = """
feeds:
  - url: https://example.com/rss
    name: Example Blog
    tags: [tech, ai]
  - url: https://another.com/feed
    name: Another Feed
    tags: [crypto]

delivery:
  telegram:
    enabled: true
    bot_token: test-token
    chat_id: "12345"
  discord:
    enabled: false
    webhook_url: ""

mimo:
  api_url: https://test.example.com/v1
  model: test-model
  max_tokens: 256
"""
    path = tmp_path / "feeds.yaml"
    path.write_text(content)
    return str(path)


class TestConfig:
    def test_load_config(self, config_file):
        config = load_config(config_file, interval=60)
        assert len(config.feeds) == 2
        assert config.feeds[0].name == "Example Blog"
        assert config.feeds[0].tags == ["tech", "ai"]
        assert config.interval == 60

    def test_delivery_config(self, config_file):
        config = load_config(config_file)
        assert config.delivery.telegram.enabled is True
        assert config.delivery.telegram.bot_token == "test-token"
        assert config.delivery.discord.enabled is False

    def test_mimo_config(self, config_file):
        config = load_config(config_file)
        assert config.mimo.api_url == "https://test.example.com/v1"
        assert config.mimo.model == "test-model"
        assert config.mimo.max_tokens == 256

    def test_missing_file(self):
        with pytest.raises(FileNotFoundError):
            load_config("/nonexistent/path.yaml")

    def test_env_expansion(self, tmp_path, monkeypatch):
        monkeypatch.setenv("MY_TOKEN", "secret123")
        content = """
feeds:
  - url: https://example.com/rss
    name: Test
delivery:
  telegram:
    enabled: true
    bot_token: ${MY_TOKEN}
    chat_id: "1"
"""
        path = tmp_path / "feeds.yaml"
        path.write_text(content)
        config = load_config(str(path))
        assert config.delivery.telegram.bot_token == "secret123"
