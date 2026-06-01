from __future__ import annotations

import sqlite3
import os
from datetime import datetime, date, timedelta
from contextlib import contextmanager

DB_PATH = os.getenv("DB_PATH", "sweat_or_fat.db")


@contextmanager
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db():
    with get_db() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                telegram_id TEXT PRIMARY KEY,
                display_name TEXT NOT NULL,
                registered_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS daily_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                telegram_id TEXT NOT NULL,
                date TEXT NOT NULL,
                steps INTEGER DEFAULT 0,
                flights INTEGER DEFAULT 0,
                logged_at TEXT NOT NULL,
                FOREIGN KEY (telegram_id) REFERENCES users(telegram_id),
                UNIQUE(telegram_id, date)
            );

            CREATE TABLE IF NOT EXISTS debts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                loser_id TEXT NOT NULL,
                month TEXT NOT NULL,
                settled INTEGER DEFAULT 0,
                settled_at TEXT,
                FOREIGN KEY (loser_id) REFERENCES users(loser_id)
            );
        """)


# ─── User operations ───


def register_user(telegram_id: str, display_name: str) -> bool:
    """Register a user. Returns True if new, False if already exists."""
    with get_db() as conn:
        existing = conn.execute(
            "SELECT 1 FROM users WHERE telegram_id = ?", (telegram_id,)
        ).fetchone()
        if existing:
            return False
        conn.execute(
            "INSERT INTO users (telegram_id, display_name, registered_at) VALUES (?, ?, ?)",
            (telegram_id, display_name, datetime.now().isoformat()),
        )
        return True


def get_all_users() -> list[dict]:
    with get_db() as conn:
        rows = conn.execute("SELECT * FROM users").fetchall()
        return [dict(r) for r in rows]


def get_user(telegram_id: str) -> dict | None:
    with get_db() as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE telegram_id = ?", (telegram_id,)
        ).fetchone()
        return dict(row) if row else None


# ─── Daily log operations ───


def log_daily(telegram_id: str, log_date: str, steps: int, flights: int) -> dict:
    """Upsert a daily log. Returns the saved record."""
    now = datetime.now().isoformat()
    with get_db() as conn:
        conn.execute(
            """
            INSERT INTO daily_logs (telegram_id, date, steps, flights, logged_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(telegram_id, date)
            DO UPDATE SET steps = excluded.steps, flights = excluded.flights, logged_at = excluded.logged_at
            """,
            (telegram_id, log_date, steps, flights, now),
        )
        row = conn.execute(
            "SELECT * FROM daily_logs WHERE telegram_id = ? AND date = ?",
            (telegram_id, log_date),
        ).fetchone()
        return dict(row)


def get_logs_for_date(log_date: str) -> list[dict]:
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM daily_logs WHERE date = ?", (log_date,)
        ).fetchall()
        return [dict(r) for r in rows]


def get_users_who_logged_today(log_date: str) -> set[str]:
    with get_db() as conn:
        rows = conn.execute(
            "SELECT telegram_id FROM daily_logs WHERE date = ?", (log_date,)
        ).fetchall()
        return {r["telegram_id"] for r in rows}


def get_weekly_totals(week_start: str, week_end: str) -> list[dict]:
    """Get total steps and flights per user for a date range (inclusive)."""
    with get_db() as conn:
        rows = conn.execute(
            """
            SELECT
                u.telegram_id,
                u.display_name,
                COALESCE(SUM(d.steps), 0) as total_steps,
                COALESCE(SUM(d.flights), 0) as total_flights,
                COUNT(d.id) as days_logged
            FROM users u
            LEFT JOIN daily_logs d ON u.telegram_id = d.telegram_id
                AND d.date >= ? AND d.date <= ?
            GROUP BY u.telegram_id
            ORDER BY total_steps DESC
            """,
            (week_start, week_end),
        ).fetchall()
        return [dict(r) for r in rows]


def get_monthly_weekly_results(month_start: str, month_end: str) -> list[dict]:
    """Get weekly totals broken into each week within a month."""
    # We'll compute this from daily_logs directly
    with get_db() as conn:
        rows = conn.execute(
            """
            SELECT
                u.telegram_id,
                u.display_name,
                COALESCE(SUM(d.steps), 0) as total_steps,
                COALESCE(SUM(d.flights), 0) as total_flights,
                COUNT(d.id) as days_logged
            FROM users u
            LEFT JOIN daily_logs d ON u.telegram_id = d.telegram_id
                AND d.date >= ? AND d.date <= ?
            GROUP BY u.telegram_id
            """,
            (month_start, month_end),
        ).fetchall()
        return [dict(r) for r in rows]


def get_user_stats(telegram_id: str, num_weeks: int = 4) -> list[dict]:
    """Get a user's weekly stats for the last N weeks."""
    today = date.today()
    results = []
    for i in range(num_weeks):
        week_end = today - timedelta(days=today.weekday()) - timedelta(weeks=i - 1) - timedelta(days=1)
        week_start = week_end - timedelta(days=6)
        if week_start > today:
            continue
        actual_end = min(week_end, today)

        with get_db() as conn:
            row = conn.execute(
                """
                SELECT
                    COALESCE(SUM(steps), 0) as total_steps,
                    COALESCE(SUM(flights), 0) as total_flights,
                    COUNT(*) as days_logged
                FROM daily_logs
                WHERE telegram_id = ? AND date >= ? AND date <= ?
                """,
                (telegram_id, week_start.isoformat(), actual_end.isoformat()),
            ).fetchone()
            results.append(
                {
                    "week_start": week_start.isoformat(),
                    "week_end": actual_end.isoformat(),
                    "total_steps": row["total_steps"],
                    "total_flights": row["total_flights"],
                    "days_logged": row["days_logged"],
                }
            )
    return results


# ─── Debt operations ───


def add_debt(loser_id: str, month: str):
    with get_db() as conn:
        conn.execute(
            "INSERT INTO debts (loser_id, month, settled) VALUES (?, ?, 0)",
            (loser_id, month),
        )


def get_unsettled_debts() -> list[dict]:
    with get_db() as conn:
        rows = conn.execute(
            """
            SELECT d.*, u.display_name
            FROM debts d
            JOIN users u ON d.loser_id = u.telegram_id
            WHERE d.settled = 0
            ORDER BY d.month DESC
            """,
        ).fetchall()
        return [dict(r) for r in rows]


def settle_debt(loser_id: str) -> bool:
    """Settle the oldest unsettled debt for a user. Returns True if found."""
    with get_db() as conn:
        debt = conn.execute(
            "SELECT id FROM debts WHERE loser_id = ? AND settled = 0 ORDER BY month ASC LIMIT 1",
            (loser_id,),
        ).fetchone()
        if not debt:
            return False
        conn.execute(
            "UPDATE debts SET settled = 1, settled_at = ? WHERE id = ?",
            (datetime.now().isoformat(), debt["id"]),
        )
        return True
