
import sqlite3
import json
import uuid

from pathlib import Path
from datetime import datetime, timezone
from contextlib import contextmanager


DB_PATH = (
    Path(__file__).resolve().parents[1]
    / "data"
    / "trendpilot.db"
)


def current_timestamp():
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def get_connection():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(str(DB_PATH), timeout=30)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")

    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def init_db():
    """Create all TrendPilot database tables."""

    with get_connection() as conn:

        conn.execute("""
            CREATE TABLE IF NOT EXISTS generation_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                request_id TEXT UNIQUE NOT NULL,
                topic TEXT NOT NULL,
                platform TEXT,
                tone TEXT,
                audience TEXT,
                output_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS tool_execution_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                generation_id INTEGER NOT NULL,
                tool_name TEXT NOT NULL,
                status TEXT NOT NULL,
                details_json TEXT,
                created_at TEXT NOT NULL,
                FOREIGN KEY (generation_id)
                    REFERENCES generation_history(id)
                    ON DELETE CASCADE
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS evaluation_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                generation_id INTEGER NOT NULL,
                review_score REAL,
                review_status TEXT,
                feedback TEXT,
                created_at TEXT NOT NULL,
                FOREIGN KEY (generation_id)
                    REFERENCES generation_history(id)
                    ON DELETE CASCADE
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS user_preferences (
                preference_key TEXT PRIMARY KEY,
                preference_value TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)


def save_generation(final_output, request_id=None):
    """Save a completed generation and return its database ID."""

    if not isinstance(final_output, dict):
        raise TypeError("final_output must be a dictionary.")

    request_id = request_id or str(uuid.uuid4())

    with get_connection() as conn:

        cursor = conn.execute("""
            INSERT INTO generation_history (
                request_id, topic, platform, tone,
                audience, output_json, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            request_id,
            final_output.get("topic", "Unknown"),
            final_output.get("platform"),
            final_output.get("tone"),
            final_output.get("audience"),
            json.dumps(final_output, ensure_ascii=False),
            current_timestamp(),
        ))

        return cursor.lastrowid


def save_tool_events(generation_id, events):
    """Save the tools executed during a generation."""

    saved_count = 0

    with get_connection() as conn:

        for event in events:

            conn.execute("""
                INSERT INTO tool_execution_logs (
                    generation_id, tool_name,
                    status, details_json, created_at
                )
                VALUES (?, ?, ?, ?, ?)
            """, (
                generation_id,
                event.get("tool", "unknown"),
                event.get("status", "unknown"),
                json.dumps(event, ensure_ascii=False),
                current_timestamp(),
            ))

            saved_count += 1

    return saved_count


def save_evaluation(
    generation_id,
    score,
    status,
    feedback,
):
    """Save content review and evaluation information."""

    with get_connection() as conn:

        cursor = conn.execute("""
            INSERT INTO evaluation_logs (
                generation_id, review_score,
                review_status, feedback, created_at
            )
            VALUES (?, ?, ?, ?, ?)
        """, (
            generation_id,
            score,
            status,
            feedback,
            current_timestamp(),
        ))

        return cursor.lastrowid


def get_generation(generation_id):
    """Retrieve one previous generation by its database ID."""

    with get_connection() as conn:

        row = conn.execute("""
            SELECT * FROM generation_history
            WHERE id = ?
        """, (generation_id,)).fetchone()

    if row is None:
        return None

    result = dict(row)
    result["output"] = json.loads(result.pop("output_json"))

    return result


def get_recent_generations(limit=10):
    """Retrieve the most recent generated content."""

    limit = max(1, min(limit, 100))

    with get_connection() as conn:

        rows = conn.execute("""
            SELECT * FROM generation_history
            ORDER BY id DESC
            LIMIT ?
        """, (limit,)).fetchall()

    results = []

    for row in rows:
        item = dict(row)
        item["output"] = json.loads(item.pop("output_json"))
        results.append(item)

    return results


def search_generations(topic, limit=5):
    """Find previous generations matching a topic."""

    limit = max(1, min(limit, 50))

    with get_connection() as conn:

        rows = conn.execute("""
            SELECT * FROM generation_history
            WHERE topic LIKE ?
            ORDER BY id DESC
            LIMIT ?
        """, (f"%{topic}%", limit)).fetchall()

    results = []

    for row in rows:
        item = dict(row)
        item["output"] = json.loads(item.pop("output_json"))
        results.append(item)

    return results


def save_preference(key, value):
    """Save or update a user preference."""

    with get_connection() as conn:

        conn.execute("""
            INSERT INTO user_preferences (
                preference_key, preference_value, updated_at
            )
            VALUES (?, ?, ?)

            ON CONFLICT(preference_key)
            DO UPDATE SET
                preference_value = excluded.preference_value,
                updated_at = excluded.updated_at
        """, (
            key,
            json.dumps(value, ensure_ascii=False),
            current_timestamp(),
        ))


def get_preferences():
    """Retrieve all saved user preferences."""

    with get_connection() as conn:

        rows = conn.execute("""
            SELECT preference_key, preference_value
            FROM user_preferences
        """).fetchall()

    return {
        row["preference_key"]: json.loads(
            row["preference_value"]
        )
        for row in rows
    }
