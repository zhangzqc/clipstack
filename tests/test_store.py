"""Tests for clipstack core store."""

import json
import os
import tempfile

import pytest

from clipstack.store import ClipStore, ClipStackError, EntryNotFoundError


@pytest.fixture
def store(tmp_path):
    """Create a temporary ClipStore for testing."""
    db_path = str(tmp_path / "test.db")
    return ClipStore(db_path=db_path)


class TestPush:
    def test_push_basic(self, store):
        entry = store.push("hello world")
        assert entry["id"] is not None
        assert entry["content"] == "hello world"
        assert entry["pinned"] is False
        assert entry["access_count"] == 0

    def test_push_with_tags(self, store):
        entry = store.push("nginx config", tags=["nginx", "config"])
        assert entry["tags"] == ["nginx", "config"]

    def test_push_empty_raises(self, store):
        with pytest.raises(ClipStackError, match="empty"):
            store.push("   ")

    def test_push_multiline(self, store):
        content = "line1\nline2\nline3"
        entry = store.push(content)
        assert entry["content"] == content

    def test_push_unicode(self, store):
        entry = store.push("你好世界 🌍")
        assert entry["content"] == "你好世界 🌍"


class TestPop:
    def test_pop_basic(self, store):
        store.push("first")
        store.push("second")
        entry = store.pop()
        assert entry["content"] == "second"

    def test_pop_lifo_order(self, store):
        store.push("a")
        store.push("b")
        store.push("c")
        assert store.pop()["content"] == "c"
        assert store.pop()["content"] == "b"
        assert store.pop()["content"] == "a"

    def test_pop_empty_raises(self, store):
        with pytest.raises(EntryNotFoundError):
            store.pop()

    def test_pop_pinned_last(self, store):
        """Pinned entries should be popped last."""
        store.push("normal")
        pinned = store.push("important")
        store.pin(pinned["id"])
        # Pop should return normal first (pinned stays)
        entry = store.pop()
        assert entry["content"] == "normal"


class TestPeek:
    def test_peek_basic(self, store):
        store.push("hello")
        entries = store.peek()
        assert len(entries) == 1
        assert entries[0]["content"] == "hello"

    def test_peek_n(self, store):
        for i in range(5):
            store.push(f"item-{i}")
        entries = store.peek(n=3)
        assert len(entries) == 3

    def test_peek_increments_access(self, store):
        store.push("test")
        entries = store.peek()
        # Peek again to check access count
        entry = store.get(entries[0]["id"])
        assert entry["access_count"] >= 1

    def test_peek_empty(self, store):
        assert store.peek() == []


class TestList:
    def test_list_basic(self, store):
        store.push("alpha")
        store.push("beta")
        entries = store.list_entries()
        assert len(entries) == 2

    def test_list_limit(self, store):
        for i in range(30):
            store.push(f"item-{i}")
        entries = store.list_entries(limit=10)
        assert len(entries) == 10

    def test_list_by_tag(self, store):
        store.push("nginx stuff", tags=["nginx"])
        store.push("docker stuff", tags=["docker"])
        entries = store.list_entries(tag="nginx")
        assert len(entries) == 1
        assert "nginx" in entries[0]["tags"]

    def test_list_pinned_only(self, store):
        e1 = store.push("normal")
        store.pin(e1["id"])
        store.push("also normal")
        pinned = store.list_entries(pinned_only=True)
        assert len(pinned) == 1
        assert pinned[0]["pinned"] == 1

    def test_list_empty(self, store):
        assert store.list_entries() == []


class TestSearch:
    def test_search_basic(self, store):
        store.push("my api key is abc123")
        store.push("database connection string")
        results = store.search("api")
        assert len(results) == 1
        assert "api" in results[0]["content"]

    def test_search_by_tag(self, store):
        store.push("config data", tags=["production"])
        store.push("config data", tags=["staging"])
        results = store.search("production")
        assert len(results) == 1

    def test_search_no_results(self, store):
        store.push("hello")
        assert store.search("nonexistent") == []

    def test_search_multiple_terms(self, store):
        store.push("nginx reverse proxy config")
        store.push("docker compose file")
        results = store.search("nginx proxy")
        assert len(results) == 1


class TestGet:
    def test_get_basic(self, store):
        pushed = store.push("test content")
        entry = store.get(pushed["id"])
        assert entry["content"] == "test content"

    def test_get_not_found(self, store):
        with pytest.raises(EntryNotFoundError):
            store.get(99999)


class TestDelete:
    def test_delete_basic(self, store):
        entry = store.push("to delete")
        store.delete(entry["id"])
        with pytest.raises(EntryNotFoundError):
            store.get(entry["id"])

    def test_delete_not_found(self, store):
        with pytest.raises(EntryNotFoundError):
            store.delete(99999)


class TestPin:
    def test_pin_basic(self, store):
        entry = store.push("important")
        result = store.pin(entry["id"])
        assert result["pinned"] == 1

    def test_unpin(self, store):
        entry = store.push("important")
        store.pin(entry["id"])
        result = store.unpin(entry["id"])
        assert result["pinned"] == 0

    def test_pin_not_found(self, store):
        with pytest.raises(EntryNotFoundError):
            store.pin(99999)


class TestTag:
    def test_tag_basic(self, store):
        entry = store.push("some content")
        result = store.tag(entry["id"], ["prod", "v2"])
        assert result["tags"] == ["prod", "v2"]

    def test_tag_replaces(self, store):
        entry = store.push("data", tags=["old"])
        result = store.tag(entry["id"], ["new"])
        assert result["tags"] == ["new"]

    def test_tag_not_found(self, store):
        with pytest.raises(EntryNotFoundError):
            store.tag(99999, ["test"])


class TestClear:
    def test_clear_basic(self, store):
        store.push("a")
        store.push("b")
        count = store.clear()
        assert count == 2
        assert store.list_entries() == []

    def test_clear_preserves_pinned(self, store):
        e = store.push("pinned")
        store.pin(e["id"])
        store.push("not pinned")
        count = store.clear()
        assert count == 1
        assert store.stats()["total_entries"] == 1

    def test_clear_all(self, store):
        e = store.push("pinned")
        store.pin(e["id"])
        store.push("not pinned")
        count = store.clear(include_pinned=True)
        assert count == 2
        assert store.stats()["total_entries"] == 0


class TestStats:
    def test_stats_basic(self, store):
        store.push("a")
        store.push("b")
        stats = store.stats()
        assert stats["total_entries"] == 2
        assert stats["pinned_entries"] == 0
        assert stats["db_size_bytes"] > 0
