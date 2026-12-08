
import sqlite3
import streamlit as st

from pathlib import Path


_DB_PATH = str(
    Path(__file__).resolve().parent.parent.parent / "data.db"
)


@st.cache_resource
def _get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(
        _DB_PATH,
        check_same_thread=False,
        timeout=10,
    )
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db() -> None:
    conn = _get_connection()

    with conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS exercises (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id),
                exercise_name TEXT NOT NULL,
                reps INTEGER NOT NULL DEFAULT 0,
                sets INTEGER NOT NULL DEFAULT 0,
                time INTEGER NOT NULL DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )


def get_user(username: str):
    conn = _get_connection()

    return conn.execute(
        "SELECT * FROM users WHERE username = ?",
        (username,),
    ).fetchone()


def create_user(username: str):
    conn = _get_connection()

    with conn:
        conn.execute(
            "INSERT INTO users (username) VALUES (?)",
            (username,),
        )

    return get_user(username)


def get_or_create_user(username: str):
    conn = _get_connection()

    with conn:
        conn.execute(
            "INSERT OR IGNORE INTO users (username) VALUES (?)",
            (username,),
        )

    return get_user(username)


def add_exercise(user_id, exercise_name, reps, sets, time):
    conn = _get_connection()

    reps = max(0, int(reps or 0))
    sets = max(0, int(sets or 0))
    duration_seconds = max(0, int(round(float(time or 0))))

    with conn:
        existing = conn.execute(
            """
            SELECT id
            FROM exercises
            WHERE user_id = ?
              AND exercise_name = ?
              AND DATE(created_at, 'localtime') = DATE('now', 'localtime')
            ORDER BY id DESC
            LIMIT 1
            """,
            (user_id, exercise_name),
        ).fetchone()

        if existing:
            conn.execute(
                """
                UPDATE exercises
                SET reps = reps + ?,
                    sets = sets + ?,
                    time = time + ?
                WHERE id = ?
                """,
                (reps, sets, duration_seconds, existing["id"]),
            )
        else:
            conn.execute(
                """
                INSERT INTO exercises
                    (user_id, exercise_name, reps, sets, time)
                VALUES (?, ?, ?, ?, ?)
                """,
                (user_id, exercise_name, reps, sets, duration_seconds),
            )


def get_users_exercises(user_id):
    conn = _get_connection()

    return conn.execute(
        """
        SELECT *
        FROM exercises
        WHERE user_id = ?
        ORDER BY created_at DESC
        """,
        (user_id,),
    ).fetchall()
