"""RSS/Atom feed fetching and parsing."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

import aiohttp
import feedparser

from .config import FeedConfig
from .storage import FeedEntry, Storage

logger = logging.getLogger(__name__)


@dataclass
class ParsedFeed:
    name: str
    url: str
    tags: list[str]
    entries: list[FeedEntry] = field(default_factory=list)
    error: Optional[str] = None


class FeedFetcher:
    """Async RSS/Atom feed fetcher with deduplication."""

    def __init__(self, storage: Storage, timeout: int = 30):
        self.storage = storage
        self.timeout = aiohttp.ClientTimeout(total=timeout)
        self._session: Optional[aiohttp.ClientSession] = None

    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(
                timeout=self.timeout,
                headers={"User-Agent": "MiMo-BlogWatcher/0.1"},
            )
        return self._session

    async def fetch_feed(self, feed_config: FeedConfig) -> ParsedFeed:
        """Fetch and parse a single feed."""
        result = ParsedFeed(
            name=feed_config.name or feed_config.url,
            url=feed_config.url,
            tags=feed_config.tags,
        )

        try:
            session = await self._get_session()
            async with session.get(feed_config.url) as resp:
                if resp.status != 200:
                    result.error = f"HTTP {resp.status}"
                    self.storage.log_fetch(result.name, 0, 0, "error", result.error)
                    return result
                content = await resp.read()

            feed = feedparser.parse(content)

            if feed.bozo and not feed.entries:
                result.error = f"Parse error: {feed.bozo_exception}"
                self.storage.log_fetch(result.name, 0, 0, "error", result.error)
                return result

            new_count = 0
            for entry in feed.entries:
                title = entry.get("title", "Untitled")
                link = entry.get("link", "")
                published = entry.get("published", entry.get("updated", ""))
                summary = entry.get("summary", entry.get("description", ""))

                entry_hash = Storage.compute_hash(result.name, link, title)
                if self.storage.is_seen(entry_hash):
                    continue

                feed_entry = FeedEntry(
                    feed_name=result.name,
                    title=title,
                    link=link,
                    published=published,
                    summary=summary[:2000],
                    entry_hash=entry_hash,
                )
                result.entries.append(feed_entry)
                new_count += 1

            self.storage.log_fetch(result.name, len(feed.entries), new_count)
            logger.info(
                "Fetched %s: %d total, %d new",
                result.name, len(feed.entries), new_count,
            )

        except asyncio.TimeoutError:
            result.error = "Timeout"
            self.storage.log_fetch(result.name, 0, 0, "error", "Timeout")
            logger.warning("Timeout fetching %s", result.name)
        except Exception as e:
            result.error = str(e)
            self.storage.log_fetch(result.name, 0, 0, "error", str(e))
            logger.error("Error fetching %s: %s", result.name, e)

        return result

    async def fetch_all(self, feeds: list[FeedConfig]) -> list[ParsedFeed]:
        """Fetch all feeds concurrently."""
        tasks = [self.fetch_feed(fc) for fc in feeds]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        parsed = []
        for r in results:
            if isinstance(r, Exception):
                logger.error("Unexpected error: %s", r)
                continue
            parsed.append(r)
        return parsed

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()
