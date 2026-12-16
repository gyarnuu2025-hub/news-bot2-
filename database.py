import os
import sqlite3
from contextlib import closing
from pathlib import Path

DB_PATH = Path(os.getenv("DB_PATH", "data/construction.db"))


def get_connection():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with closing(get_connection()) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                telegram_message_id INTEGER NOT NULL,
                chat_id INTEGER NOT NULL,
                chat_title TEXT,
                user_id INTEGER NOT NULL,
                username TEXT,
                full_name TEXT,
                message_time TEXT NOT NULL,
                text TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(chat_id, telegram_message_id)
            )
        """)
        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_messages_time
            ON messages(message_time)
        """)
        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_messages_chat_time
            ON messages(chat_id, message_time)
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                site_name TEXT,
                category TEXT,
                description TEXT NOT NULL,
                requested_by TEXT,
                assigned_to TEXT,
                status TEXT DEFAULT 'pending',
                due_date TEXT,
                source_message_id INTEGER,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)
        # Phase 2 adds these tables only. Existing Phase 1 messages/tasks and
        # their IDs are left exactly as they are.
        conn.execute("""
            CREATE TABLE IF NOT EXISTS summary_runs (
                summary_date TEXT PRIMARY KEY,
                status TEXT NOT NULL,
                attempts INTEGER NOT NULL DEFAULT 0,
                last_attempt_at TEXT,
                sent_at TEXT,
                error TEXT
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS summary_deliveries (
                summary_date TEXT NOT NULL,
                recipient_id INTEGER NOT NULL,
                sent_at TEXT,
                PRIMARY KEY (summary_date, recipient_id)
            )
        """)
        conn.commit()


def save_message(**data):
    with closing(get_connection()) as conn:
        conn.execute("""
            INSERT INTO messages (
                telegram_message_id, chat_id, chat_title, user_id,
                username, full_name, message_time, text
            ) VALUES (
                :telegram_message_id, :chat_id, :chat_title, :user_id,
                :username, :full_name, :message_time, :text
            )
            ON CONFLICT(chat_id, telegram_message_id) DO UPDATE SET
                chat_title = excluded.chat_title,
                username = excluded.username,
                full_name = excluded.full_name,
                text = excluded.text
        """, data)
        conn.commit()


def get_daily_messages(start_time, end_time, chat_id=None):
    query = """
        SELECT * FROM messages
        WHERE message_time >= ? AND message_time <= ?
    """
    params = [start_time, end_time]
    if chat_id is not None:
        query += " AND chat_id = ?"
        params.append(chat_id)
    query += " ORDER BY message_time ASC"
    with closing(get_connection()) as conn:
        return conn.execute(query, params).fetchall()


def get_stats(start_time, end_time):
    with closing(get_connection()) as conn:
        row = conn.execute("""
            SELECT COUNT(*) AS total, COUNT(DISTINCT user_id) AS people
            FROM messages
            WHERE message_time >= ? AND message_time <= ?
        """, (start_time, end_time)).fetchone()
    return row["total"], row["people"]


def claim_summary_run(summary_date, now_iso, retry_before_iso, max_attempts=3):
    """
    Claim today's automatic summary so restarts do not send it repeatedly.

    Returns True when this process should generate/send it now. A failed run
    can be retried after retry_before_iso, up to max_attempts. A run left in
    'sending' by a crash can also be claimed again after that time.
    """
    with closing(get_connection()) as conn:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute(
            "SELECT status, attempts, last_attempt_at FROM summary_runs WHERE summary_date = ?",
            (summary_date,),
        ).fetchone()

        if row is None:
            conn.execute(
                """
                INSERT INTO summary_runs (
                    summary_date, status, attempts, last_attempt_at, error
                ) VALUES (?, 'sending', 1, ?, NULL)
                """,
                (summary_date, now_iso),
            )
            conn.commit()
            return True

        if row["status"] == "sent" or row["attempts"] >= max_attempts:
            conn.commit()
            return False

        if row["last_attempt_at"] and row["last_attempt_at"] > retry_before_iso:
            conn.commit()
            return False

        conn.execute(
            """
            UPDATE summary_runs
            SET status = 'sending', attempts = attempts + 1,
                last_attempt_at = ?, error = NULL
            WHERE summary_date = ?
            """,
            (now_iso, summary_date),
        )
        conn.commit()
        return True


def summary_recipient_already_sent(summary_date, recipient_id):
    with closing(get_connection()) as conn:
        row = conn.execute(
            """
            SELECT sent_at FROM summary_deliveries
            WHERE summary_date = ? AND recipient_id = ?
            """,
            (summary_date, recipient_id),
        ).fetchone()
    return bool(row and row["sent_at"])


def mark_summary_recipient_sent(summary_date, recipient_id, sent_at_iso):
    with closing(get_connection()) as conn:
        conn.execute(
            """
            INSERT INTO summary_deliveries (summary_date, recipient_id, sent_at)
            VALUES (?, ?, ?)
            ON CONFLICT(summary_date, recipient_id)
            DO UPDATE SET sent_at = excluded.sent_at
            """,
            (summary_date, recipient_id, sent_at_iso),
        )
        conn.commit()


def finish_summary_run(summary_date, success, now_iso, error=None):
    with closing(get_connection()) as conn:
        conn.execute(
            """
            UPDATE summary_runs
            SET status = ?, sent_at = ?, error = ?
            WHERE summary_date = ?
            """,
            (
                "sent" if success else "failed",
                now_iso if success else None,
                None if success else (str(error)[:500] if error else "Unknown error"),
                summary_date,
            ),
        )
        conn.commit()
