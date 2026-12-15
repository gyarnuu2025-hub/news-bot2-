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
