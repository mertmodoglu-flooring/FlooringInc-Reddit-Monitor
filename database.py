"""SQLite operations for tracking seen Reddit posts."""

import sqlite3
import logging
from datetime import datetime, timedelta, timezone
from typing import Any

logger = logging.getLogger(__name__)


def init_db(db_path: str) -> sqlite3.Connection:
    """Initialize the SQLite database and create the table if needed."""
    conn = sqlite3.connect(db_path)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS seen_posts (
            post_id TEXT PRIMARY KEY,
            post_type TEXT NOT NULL,
            title TEXT,
            body_snippet TEXT,
            author TEXT,
            subreddit TEXT,
            url TEXT,
            permalink TEXT,
            matched_keyword TEXT,
            created_utc REAL,
            detected_at TEXT NOT NULL
        )
    """)
    conn.commit()
    logger.info("Database initialized at %s", db_path)
    return conn


def is_duplicate(conn: sqlite3.Connection, post_id: str) -> bool:
    """Check if a post has already been seen."""
    cursor = conn.execute(
        "SELECT 1 FROM seen_posts WHERE post_id = ?", (post_id,)
    )
    return cursor.fetchone() is not None


def insert_post(conn: sqlite3.Connection, post: dict[str, Any]) -> None:
    """Insert a new post record into the database."""
    conn.execute(
        """INSERT OR IGNORE INTO seen_posts
           (post_id, post_type, title, body_snippet, author, subreddit,
            url, permalink, matched_keyword, created_utc, detected_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            post["post_id"],
            post["post_type"],
            post.get("title", ""),
            post.get("body_snippet", ""),
            post.get("author", ""),
            post.get("subreddit", ""),
            post.get("url", ""),
            post.get("permalink", ""),
            post.get("matched_keyword", ""),
            post.get("created_utc", 0),
            datetime.now(timezone.utc).isoformat(),
        ),
    )
    conn.commit()


def cleanup_old_entries(conn: sqlite3.Connection, days: int = 30) -> int:
    """Remove entries older than the specified number of days. Returns count removed."""
    cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    cursor = conn.execute(
        "DELETE FROM seen_posts WHERE detected_at < ?", (cutoff,)
    )
    conn.commit()
    removed = cursor.rowcount
    if removed:
        logger.info("Cleaned up %d entries older than %d days", removed, days)
    return removed
