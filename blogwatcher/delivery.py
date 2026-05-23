"""Delivery hooks for Telegram and Discord notifications."""

from __future__ import annotations

import asyncio
import logging
from typing import Optional

import aiohttp

from .config import DeliveryConfig
from .storage import FeedEntry

logger = logging.getLogger(__name__)


class DeliveryManager:
    """Manages notification delivery to configured channels."""

    def __init__(self, config: DeliveryConfig):
        self.config = config
        self._session: Optional[aiohttp.ClientSession] = None

    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
        return self._session

    def _format_message(self, entry: FeedEntry) -> str:
        """Format an entry into a readable notification message."""
        lines = []
        tags_str = ""
        if hasattr(entry, '_tags') and entry._tags:
            tags_str = " | " + ", ".join(entry._tags)

        lines.append(f"📰 *{entry.feed_name}*{tags_str}")
        lines.append(f"**{entry.title}**")
        lines.append("")

        if entry.ai_summary:
            lines.append(entry.ai_summary)
        elif entry.summary:
            lines.append(entry.summary[:300])

        lines.append("")
        lines.append(f"🔗 [Read more]({entry.link})")
        return "\n".join(lines)

    def _format_discord_embed(self, entry: FeedEntry) -> dict:
        """Format entry as a Discord webhook embed."""
        description = entry.ai_summary or entry.summary[:300] or "No summary available."
        return {
            "embeds": [{
                "title": entry.title[:256],
                "description": description[:4096],
                "url": entry.link,
                "color": 0x5865F2,
                "footer": {"text": f"📰 {entry.feed_name}"},
            }]
        }

    async def deliver_telegram(self, entry: FeedEntry) -> bool:
        """Send notification to Telegram."""
        if not self.config.telegram.enabled:
            return False
        if not self.config.telegram.bot_token or not self.config.telegram.chat_id:
            logger.warning("Telegram not configured (missing token or chat_id)")
            return False

        try:
            session = await self._get_session()
            url = f"https://api.telegram.org/bot{self.config.telegram.bot_token}/sendMessage"
            payload = {
                "chat_id": self.config.telegram.chat_id,
                "text": self._format_message(entry),
                "parse_mode": "Markdown",
                "disable_web_page_preview": False,
            }
            async with session.post(url, json=payload) as resp:
                if resp.status == 200:
                    logger.debug("Telegram delivery OK: %s", entry.title)
                    return True
                body = await resp.text()
                logger.warning("Telegram delivery failed (%d): %s", resp.status, body[:200])
                return False
        except Exception as e:
            logger.error("Telegram delivery error: %s", e)
            return False

    async def deliver_discord(self, entry: FeedEntry) -> bool:
        """Send notification to Discord webhook."""
        if not self.config.discord.enabled:
            return False
        if not self.config.discord.webhook_url:
            logger.warning("Discord not configured (missing webhook_url)")
            return False

        try:
            session = await self._get_session()
            payload = self._format_discord_embed(entry)
            async with session.post(self.config.discord.webhook_url, json=payload) as resp:
                if resp.status in (200, 204):
                    logger.debug("Discord delivery OK: %s", entry.title)
                    return True
                body = await resp.text()
                logger.warning("Discord delivery failed (%d): %s", resp.status, body[:200])
                return False
        except Exception as e:
            logger.error("Discord delivery error: %s", e)
            return False

    async def deliver(self, entry: FeedEntry) -> dict[str, bool]:
        """Deliver to all enabled channels concurrently."""
        tasks = {}
        if self.config.telegram.enabled:
            tasks["telegram"] = self.deliver_telegram(entry)
        if self.config.discord.enabled:
            tasks["discord"] = self.deliver_discord(entry)

        if not tasks:
            logger.debug("No delivery channels enabled, skipping: %s", entry.title)
            return {}

        results = {}
        for channel, coro in tasks.items():
            results[channel] = await coro
        return results

    async def deliver_batch(self, entries: list[FeedEntry]) -> int:
        """Deliver a batch of entries. Returns count of successful deliveries."""
        success = 0
        for entry in entries:
            results = await self.deliver(entry)
            if any(results.values()):
                success += 1
            # Rate limit: small delay between messages
            await asyncio.sleep(0.5)
        return success

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()
