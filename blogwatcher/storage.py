"""SQLite storage for feed deduplication and history tracking."""

from __future__ import annotations

import sqlite3
import hashlib
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional


@dataclass
class FeedEntry:
    feed_name: str
    title: str
    link: str
    published: str
    summary: str = ""
    ai_summary: str = ""
    entry_hash: str = ""


class Storage:
    """SQLite-backed storage for seen articles and summaries."""

    def __init__(self, db_path: str = "blogwatcher.db"):
        self.db_path = db_path
        self._conn: Optional[sqlite3.Connection] = None

    def _get_conn(self) -> sqlite3.Connection:
        if self._conn is None:
            self._conn = sqlite3.connect(self.db_path)
            self._conn.row_factory = sqlite3.Row
            self._conn.execute("PRAGMA journal_mode=WAL")
            self._init_tables()
        return self._conn

    def _init_tables(self) -> None:
        conn = self._get_conn()
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS seen_entries (
                entry_hash TEXT PRIMARY KEY,
                feed_name TEXT NOT NULL,
                title TEXT NOT NULL,
                link TEXT NOT NULL,
                published TEXT,
                summary TEXT,
                ai_summary TEXT,
                seen_at TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE INDEX IF NOT EXISTS idx_seen_feed
                ON seen_entries(feed_name);
            CREATE INDEX IF NOT EXISTS idx_seen_at
                ON seen_entries(seen_at);

            CREATE TABLE IF NOT EXISTS fetch_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                feed_name TEXT NOT NULL,
                fetched_at TEXT NOT NULL DEFAULT (datetime('now')),
                entries_found INTEGER DEFAULT 0,
                new_entries INTEGER DEFAULT 0,
                status TEXT DEFAULT 'ok',
                error_message TEXT
            );
        """)
        conn.commit()

    @staticmethod
    def compute_hash(feed_name: str, link: str, title: str) -> str:
        """Compute deterministic hash for deduplication."""
        raw = f"{feed_name}|{link}|{title}".encode()
        return hashlib.sha256(raw).hexdigest()[:32]

    def is_seen(self, entry_hash: str) -> bool:
        """Check if an entry has already been processed."""
        conn = self._get_conn()
        row = conn.execute(
            "SELECT 1 FROM seen_entries WHERE entry_hash = ?", (entry_hash,)
        ).fetchone()
        return row is not None

    def mark_seen(self, entry: FeedEntry) -> None:
        """Record an entry as seen."""
        conn = self._get_conn()
        if not entry.entry_hash:
            entry.entry_hash = self.compute_hash(entry.feed_name, entry.link, entry.title)
        conn.execute(
            """INSERT OR IGNORE INTO seen_entries
               (entry_hash, feed_name, title, link, published, summary, ai_summary)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (entry.entry_hash, entry.feed_name, entry.title,
             entry.link, entry.published, entry.summary, entry.ai_summary),
        )
        conn.commit()

    def log_fetch(self, feed_name: str, entries_found: int, new_entries: int,
                  status: str = "ok", error_message: str | None = None) -> None:
        """Log a fetch attempt."""
        conn = self._get_conn()
        conn.execute(
            """INSERT INTO fetch_log (feed_name, entries_found, new_entries, status, error_message)
               VALUES (?, ?, ?, ?, ?)""",
            (feed_name, entries_found, new_entries, status, error_message),
        )
        conn.commit()

    def get_recent(self, limit: int = 50) -> list[dict]:
        """Get recently seen entries."""
        conn = self._get_conn()
        rows = conn.execute(
            """SELECT feed_name, title, link, ai_summary, seen_at
               FROM seen_entries ORDER BY seen_at DESC LIMIT ?""",
            (limit,),
        ).fetchall()
        return [dict(r) for r in rows]

    def get_stats(self) -> dict:
        """Get summary statistics."""
        conn = self._get_conn()
        total = conn.execute("SELECT COUNT(*) FROM seen_entries").fetchone()[0]
        feeds = conn.execute(
            "SELECT DISTINCT feed_name FROM seen_entries"
        ).fetchall()
        return {
            "total_entries": total,
            "tracked_feeds": len(feeds),
            "feed_names": [r[0] for r in feeds],
        }

    def close(self) -> None:
        if self._conn:
            self._conn.close()
            self._conn = None
