"""Tests for BlogWatcher storage module."""

import os
import tempfile
import pytest

from blogwatcher.storage import Storage, FeedEntry


@pytest.fixture
def db():
    """Create a temporary database for testing."""
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    storage = Storage(path)
    yield storage
    storage.close()
    os.unlink(path)


class TestStorage:
    def test_compute_hash_deterministic(self):
        h1 = Storage.compute_hash("blog", "https://example.com/1", "Title")
        h2 = Storage.compute_hash("blog", "https://example.com/1", "Title")
        assert h1 == h2

    def test_compute_hash_different(self):
        h1 = Storage.compute_hash("blog", "https://example.com/1", "Title A")
        h2 = Storage.compute_hash("blog", "https://example.com/1", "Title B")
        assert h1 != h2

    def test_mark_and_check_seen(self, db):
        entry = FeedEntry(
            feed_name="test",
            title="Test Post",
            link="https://example.com/post",
            published="2024-01-01",
        )
        entry.entry_hash = Storage.compute_hash(entry.feed_name, entry.link, entry.title)

        assert not db.is_seen(entry.entry_hash)
        db.mark_seen(entry)
        assert db.is_seen(entry.entry_hash)

    def test_mark_seen_idempotent(self, db):
        entry = FeedEntry(
            feed_name="test",
            title="Test Post",
            link="https://example.com/post",
            published="2024-01-01",
        )
        db.mark_seen(entry)
        db.mark_seen(entry)  # Should not raise
        assert db.get_stats()["total_entries"] == 1

    def test_log_fetch(self, db):
        db.log_fetch("test_feed", entries_found=10, new_entries=3)
        db.log_fetch("test_feed", entries_found=10, new_entries=0, status="error", error_message="timeout")

    def test_get_recent(self, db):
        for i in range(5):
            entry = FeedEntry(
                feed_name="test",
                title=f"Post {i}",
                link=f"https://example.com/{i}",
                published="2024-01-01",
            )
            db.mark_seen(entry)

        recent = db.get_recent(limit=3)
        assert len(recent) == 3

    def test_get_stats(self, db):
        for i in range(3):
            entry = FeedEntry(
                feed_name="blog_a",
                title=f"Post {i}",
                link=f"https://a.com/{i}",
                published="2024-01-01",
            )
            db.mark_seen(entry)

        entry = FeedEntry(
            feed_name="blog_b",
            title="Other Post",
            link="https://b.com/1",
            published="2024-01-01",
        )
        db.mark_seen(entry)

        stats = db.get_stats()
        assert stats["total_entries"] == 4
        assert stats["tracked_feeds"] == 2
        assert "blog_a" in stats["feed_names"]
        assert "blog_b" in stats["feed_names"]
