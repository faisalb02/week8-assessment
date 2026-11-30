import sqlite3
from pathlib import Path
from datetime import datetime, timezone


# Database file location
DB_PATH = (
    Path(__file__).resolve().parents[1]
    / "data"
    / "task3.db"
)


def get_connection():
    """
    Connect to the Task 3 SQLite database.
    """

    DB_PATH.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    connection = sqlite3.connect(DB_PATH)

    connection.row_factory = sqlite3.Row

    return connection


def initialize_database():
    """
    Create required database tables.
    """

    connection = get_connection()

    try:
        cursor = connection.cursor()

        # Table 1: Agent audit trail
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS agent_steps (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                step INTEGER NOT NULL,
                thought TEXT,
                action TEXT,
                action_input TEXT,
                observation TEXT,
                tokens INTEGER DEFAULT 0,
                status TEXT NOT NULL
            )
        """)

        # Table 2: Actions waiting for approval
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS pending_actions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id TEXT NOT NULL,
                tool_name TEXT NOT NULL,
                action_input TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                created_at TEXT NOT NULL,
                decided_at TEXT,
                result TEXT
            )
        """)

        # Table 3: Track user agent runs
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS usage (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                run_id TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                tokens INTEGER DEFAULT 0,
                status TEXT NOT NULL
            )
        """)

        connection.commit()

    finally:
        connection.close()


def get_current_timestamp():
    """
    Return current UTC timestamp.
    """

    return datetime.now(
        timezone.utc
    ).isoformat()