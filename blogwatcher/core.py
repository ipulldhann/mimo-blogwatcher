"""Core watcher loop — orchestrates fetching, summarization, and delivery."""

from __future__ import annotations

import asyncio
import logging
import signal
from datetime import datetime, timezone

from .config import WatcherConfig
from .feeds import FeedFetcher
from .summarizer import MiMoSummarizer
from .storage import Storage
from .delivery import DeliveryManager

logger = logging.getLogger(__name__)


class BlogWatcher:
    """Main orchestrator for the blog watching pipeline."""

    def __init__(self, config: WatcherConfig):
        self.config = config
        self.storage = Storage(config.db_path)
        self.fetcher = FeedFetcher(self.storage)
        self.summarizer = MiMoSummarizer(config.mimo)
        self.delivery = DeliveryManager(config.delivery)
        self._running = False

    async def run_once(self) -> int:
        """Execute a single fetch-summarize-deliver cycle.
        
        Returns the number of new entries processed.
        """
        logger.info("Starting fetch cycle at %s", datetime.now(timezone.utc).isoformat())

        # 1. Fetch all feeds
        feeds = await self.fetcher.fetch_all(self.config.feeds)

        # 2. Collect new entries
        new_entries = []
        for feed in feeds:
            if feed.error:
                logger.warning("Feed %s error: %s", feed.name, feed.error)
            new_entries.extend(feed.entries)

        if not new_entries:
            logger.info("No new entries found")
            return 0

        logger.info("Found %d new entries, generating summaries...", len(new_entries))

        # 3. Generate AI summaries
        summarized = await self.summarizer.summarize_batch(new_entries)

        # 4. Deliver notifications
        delivered = await self.delivery.deliver_batch(summarized)

        # 5. Mark all as seen
        for entry in summarized:
            self.storage.mark_seen(entry)

        logger.info(
            "Cycle complete: %d new entries, %d delivered",
            len(new_entries), delivered,
        )
        return len(new_entries)

    async def run_loop(self) -> None:
        """Run the watcher in a continuous loop."""
        self._running = True
        loop = asyncio.get_event_loop()

        def _handle_signal(sig):
            logger.info("Received signal %s, shutting down...", sig.name)
            self._running = False

        for sig in (signal.SIGINT, signal.SIGTERM):
            loop.add_signal_handler(sig, _handle_signal, sig)

        logger.info(
            "BlogWatcher started — monitoring %d feeds every %ds",
            len(self.config.feeds), self.config.interval,
        )

        while self._running:
            try:
                await self.run_once()
            except Exception as e:
                logger.error("Error in watcher loop: %s", e, exc_info=True)

            if self._running:
                logger.info("Sleeping %ds until next cycle...", self.config.interval)
                try:
                    await asyncio.sleep(self.config.interval)
                except asyncio.CancelledError:
                    break

        await self.shutdown()

    async def shutdown(self) -> None:
        """Clean up resources."""
        logger.info("Shutting down BlogWatcher...")
        await self.fetcher.close()
        await self.summarizer.close()
        await self.delivery.close()
        self.storage.close()
