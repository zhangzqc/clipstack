"""Core storage engine for clipstack.

Uses SQLite for reliable, concurrent-safe storage of clipboard entries.
Each entry has: id, content, tags, created_at, pinned, access_count.
"""

import json
import os
import sqlite3
import time
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Generator, List, Optional, Tuple


def _default_db_path() -> str:
    """Return the default database path based on the OS."""
    if os.name == "nt":
        # Windows: %APPDATA%/clipstack/clipstack.db
        appdata = os.environ.get("APPDATA", os.path.expanduser("~"))
        return os.path.join(appdata, "clipstack", "clipstack.db")
    else:
        # Linux/macOS: ~/.local/share/clipstack/clipstack.db
        return os.path.expanduser("~/.local/share/clipstack/clipstack.db")


DEFAULT_DB_PATH = _default_db_path()


class ClipStackError(Exception):
    """Base error for clipstack."""
    pass


class EntryNotFoundError(ClipStackError):
    """Raised when an entry is not found."""
    pass


@contextmanager
def _connect(db_path: str) -> Generator[sqlite3.Connection, None, None]:
    """Context manager for database connections."""
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _init_db(conn: sqlite3.Connection) -> None:
    """Initialize the database schema."""
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS entries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            content TEXT NOT NULL,
            tags TEXT NOT NULL DEFAULT '[]',
            created_at REAL NOT NULL,
            pinned INTEGER NOT NULL DEFAULT 0,
            access_count INTEGER NOT NULL DEFAULT 0
        );
        CREATE INDEX IF NOT EXISTS idx_entries_created
            ON entries(created_at DESC);
        CREATE INDEX IF NOT EXISTS idx_entries_pinned
            ON entries(pinned DESC, created_at DESC);
        CREATE VIRTUAL TABLE IF NOT EXISTS entries_fts
            USING fts5(content, tags, content='entries', content_rowid='id');
    """)
    # Triggers to keep FTS in sync
    conn.executescript("""
        CREATE TRIGGER IF NOT EXISTS entries_ai AFTER INSERT ON entries BEGIN
            INSERT INTO entries_fts(rowid, content, tags) VALUES (new.id, new.content, new.tags);
        END;
        CREATE TRIGGER IF NOT EXISTS entries_ad AFTER DELETE ON entries BEGIN
            INSERT INTO entries_fts(entries_fts, rowid, content, tags) VALUES('delete', old.id, old.content, old.tags);
        END;
        CREATE TRIGGER IF NOT EXISTS entries_au AFTER UPDATE ON entries BEGIN
            INSERT INTO entries_fts(entries_fts, rowid, content, tags) VALUES('delete', old.id, old.content, old.tags);
            INSERT INTO entries_fts(rowid, content, tags) VALUES (new.id, new.content, new.tags);
        END;
    """)


class ClipStore:
    """Main storage interface for clipstack."""

    def __init__(self, db_path: str = DEFAULT_DB_PATH):
        self.db_path = db_path
        # Ensure DB and schema exist
        with _connect(db_path) as conn:
            _init_db(conn)

    def push(self, content: str, tags: Optional[List[str]] = None) -> dict:
        """Push content onto the stack.

        Args:
            content: The text content to store.
            tags: Optional list of tag strings.

        Returns:
            dict with id, content, tags, created_at, pinned, access_count.
        """
        if not content.strip():
            raise ClipStackError("Cannot push empty content")
        tags_json = json.dumps(tags or [], ensure_ascii=False)
        now = time.time()
        with _connect(self.db_path) as conn:
            cursor = conn.execute(
                "INSERT INTO entries (content, tags, created_at) VALUES (?, ?, ?)",
                (content, tags_json, now),
            )
            entry_id = cursor.lastrowid
        return {
            "id": entry_id,
            "content": content,
            "tags": tags or [],
            "created_at": now,
            "pinned": False,
            "access_count": 0,
        }

    def pop(self) -> dict:
        """Pop the most recent entry (pinned entries last).

        Returns:
            dict of the popped entry.

        Raises:
            EntryNotFoundError: If stack is empty.
        """
        with _connect(self.db_path) as conn:
            row = conn.execute(
                "SELECT * FROM entries ORDER BY pinned ASC, created_at DESC LIMIT 1"
            ).fetchone()
            if row is None:
                raise EntryNotFoundError("Stack is empty")
            entry = dict(row)
            conn.execute("DELETE FROM entries WHERE id = ?", (entry["id"],))
        entry["tags"] = json.loads(entry["tags"])
        return entry

    def peek(self, n: int = 1) -> List[dict]:
        """Peek at the top N entries without removing them.

        Increments access_count for peeked entries.
        """
        with _connect(self.db_path) as conn:
            rows = conn.execute(
                "SELECT * FROM entries ORDER BY pinned ASC, created_at DESC LIMIT ?",
                (n,),
            ).fetchall()
            if not rows:
                return []
            ids = [r["id"] for r in rows]
            conn.execute(
                "UPDATE entries SET access_count = access_count + 1 WHERE id IN ({})".format(
                    ",".join("?" * len(ids))
                ),
                ids,
            )
            results = []
            for r in rows:
                entry = dict(r)
                entry["tags"] = json.loads(entry["tags"])
                results.append(entry)
            return results

    def list_entries(
        self,
        limit: int = 20,
        tag: Optional[str] = None,
        pinned_only: bool = False,
    ) -> List[dict]:
        """List entries with optional filtering.

        Args:
            limit: Max entries to return.
            tag: Filter by tag.
            pinned_only: Only show pinned entries.
        """
        with _connect(self.db_path) as conn:
            query = "SELECT * FROM entries"
            conditions = []
            params = []

            if pinned_only:
                conditions.append("pinned = 1")
            if tag:
                conditions.append("tags LIKE ?")
                params.append(f'%"{tag}"%')

            if conditions:
                query += " WHERE " + " AND ".join(conditions)

            query += " ORDER BY pinned ASC, created_at DESC LIMIT ?"
            params.append(limit)

            rows = conn.execute(query, params).fetchall()
            return [
                {**dict(r), "tags": json.loads(r["tags"])}
                for r in rows
            ]

    def search(self, query: str, limit: int = 20) -> List[dict]:
        """Full-text search across content and tags.

        Args:
            query: FTS5 search query.
            limit: Max results.
        """
        with _connect(self.db_path) as conn:
            rows = conn.execute(
                """
                SELECT e.* FROM entries e
                JOIN entries_fts f ON e.id = f.rowid
                WHERE entries_fts MATCH ?
                ORDER BY e.pinned ASC, e.created_at DESC
                LIMIT ?
                """,
                (query, limit),
            ).fetchall()
            return [
                {**dict(r), "tags": json.loads(r["tags"])}
                for r in rows
            ]

    def get(self, entry_id: int) -> dict:
        """Get a specific entry by ID."""
        with _connect(self.db_path) as conn:
            row = conn.execute(
                "SELECT * FROM entries WHERE id = ?", (entry_id,)
            ).fetchone()
            if row is None:
                raise EntryNotFoundError(f"Entry {entry_id} not found")
            entry = dict(row)
            entry["tags"] = json.loads(entry["tags"])
            return entry

    def delete(self, entry_id: int) -> None:
        """Delete an entry by ID."""
        with _connect(self.db_path) as conn:
            cursor = conn.execute(
                "DELETE FROM entries WHERE id = ?", (entry_id,)
            )
            if cursor.rowcount == 0:
                raise EntryNotFoundError(f"Entry {entry_id} not found")

    def pin(self, entry_id: int) -> dict:
        """Pin an entry so it stays at the bottom of the stack."""
        with _connect(self.db_path) as conn:
            cursor = conn.execute(
                "UPDATE entries SET pinned = 1 WHERE id = ?", (entry_id,)
            )
            if cursor.rowcount == 0:
                raise EntryNotFoundError(f"Entry {entry_id} not found")
        return self.get(entry_id)

    def unpin(self, entry_id: int) -> dict:
        """Unpin an entry."""
        with _connect(self.db_path) as conn:
            cursor = conn.execute(
                "UPDATE entries SET pinned = 0 WHERE id = ?", (entry_id,)
            )
            if cursor.rowcount == 0:
                raise EntryNotFoundError(f"Entry {entry_id} not found")
        return self.get(entry_id)

    def tag(self, entry_id: int, tags: List[str]) -> dict:
        """Set tags for an entry (replaces existing tags)."""
        tags_json = json.dumps(tags, ensure_ascii=False)
        with _connect(self.db_path) as conn:
            cursor = conn.execute(
                "UPDATE entries SET tags = ? WHERE id = ?",
                (tags_json, entry_id),
            )
            if cursor.rowcount == 0:
                raise EntryNotFoundError(f"Entry {entry_id} not found")
        return self.get(entry_id)

    def clear(self, include_pinned: bool = False) -> int:
        """Clear all entries.

        Args:
            include_pinned: If True, also delete pinned entries.

        Returns:
            Number of deleted entries.
        """
        with _connect(self.db_path) as conn:
            if include_pinned:
                cursor = conn.execute("DELETE FROM entries")
            else:
                cursor = conn.execute("DELETE FROM entries WHERE pinned = 0")
            return cursor.rowcount

    def stats(self) -> dict:
        """Get storage statistics."""
        with _connect(self.db_path) as conn:
            total = conn.execute("SELECT COUNT(*) FROM entries").fetchone()[0]
            pinned = conn.execute(
                "SELECT COUNT(*) FROM entries WHERE pinned = 1"
            ).fetchone()[0]
            db_size = os.path.getsize(self.db_path) if os.path.exists(self.db_path) else 0
        return {
            "total_entries": total,
            "pinned_entries": pinned,
            "db_size_bytes": db_size,
            "db_path": self.db_path,
        }
