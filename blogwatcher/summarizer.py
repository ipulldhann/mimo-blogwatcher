"""MiMo AI-powered content summarization."""

from __future__ import annotations

import asyncio
import logging
from typing import Optional

from openai import AsyncOpenAI

from .config import MiMoConfig
from .storage import FeedEntry

logger = logging.getLogger(__name__)

SUMMARY_PROMPT = """You are a concise blog summarizer. Given the following blog post title and content, 
produce a clear, informative summary in 2-3 sentences. Focus on the key insights, 
technical details, and actionable information. Be direct and avoid filler.

Title: {title}
Content: {content}

Summary:"""


class MiMoSummarizer:
    """Async summarization client using MiMo LLM via OpenAI-compatible API."""

    def __init__(self, config: MiMoConfig):
        self.config = config
        self.client = AsyncOpenAI(
            base_url=config.api_url,
            api_key="not-needed",
        )

    async def summarize(self, entry: FeedEntry) -> str:
        """Generate an AI summary for a feed entry."""
        content = entry.summary or entry.title
        if len(content) < 50:
            return content

        prompt = SUMMARY_PROMPT.format(title=entry.title, content=content[:3000])

        try:
            response = await self.client.chat.completions.create(
                model=self.config.model,
                messages=[
                    {"role": "system", "content": "You are a concise technical blog summarizer."},
                    {"role": "user", "content": prompt},
                ],
                max_tokens=self.config.max_tokens,
                temperature=self.config.temperature,
            )
            summary = response.choices[0].message.content.strip()
            logger.debug("Summarized '%s': %d chars", entry.title, len(summary))
            return summary

        except Exception as e:
            logger.warning("Summarization failed for '%s': %s", entry.title, e)
            # Fallback: return first 200 chars of original content
            return content[:200] + "..." if len(content) > 200 else content

    async def summarize_batch(self, entries: list[FeedEntry], concurrency: int = 3) -> list[FeedEntry]:
        """Summarize a batch of entries with controlled concurrency."""
        sem = asyncio.Semaphore(concurrency)

        async def _process(entry: FeedEntry) -> FeedEntry:
            async with sem:
                entry.ai_summary = await self.summarize(entry)
                return entry

        tasks = [_process(e) for e in entries]
        return await asyncio.gather(*tasks, return_exceptions=False)

    async def close(self) -> None:
        await self.client.close()
