from __future__ import annotations

from datetime import date, timedelta
from config import POINTS
from database import get_weekly_totals, get_all_users


def get_current_week_range() -> tuple[str, str]:
    """Returns (monday, sunday) of the current week as ISO date strings."""
    today = date.today()
    monday = today - timedelta(days=today.weekday())
    sunday = monday + timedelta(days=6)
    return monday.isoformat(), sunday.isoformat()


def get_current_month_range() -> tuple[str, str]:
    """Returns (1st of month, last day of month) as ISO date strings."""
    today = date.today()
    first = today.replace(day=1)
    # Last day: go to next month's 1st, subtract 1 day
    if today.month == 12:
        last = today.replace(year=today.year + 1, month=1, day=1) - timedelta(days=1)
    else:
        last = today.replace(month=today.month + 1, day=1) - timedelta(days=1)
    return first.isoformat(), last.isoformat()


def get_weeks_in_month(month_start: str, month_end: str) -> list[tuple[str, str]]:
    """Get all (monday, sunday) week ranges that overlap with the given month."""
    start = date.fromisoformat(month_start)
    end = date.fromisoformat(month_end)
    today = date.today()

    weeks = []
    # Find the Monday on or before month start
    current_monday = start - timedelta(days=start.weekday())

    while current_monday <= end:
        week_end = current_monday + timedelta(days=6)
        # Clip to month boundaries
        effective_start = max(current_monday, start)
        effective_end = min(week_end, end, today)
        if effective_start <= effective_end:
            weeks.append((effective_start.isoformat(), effective_end.isoformat()))
        current_monday += timedelta(days=7)

    return weeks


def rank_users(totals: list[dict], key: str, ascending: bool = False) -> list[dict]:
    """Rank users by a key. Returns list with 'rank' added. Handles ties."""
    sorted_list = sorted(totals, key=lambda x: x[key], reverse=not ascending)
    ranked = []
    for i, item in enumerate(sorted_list):
        if i > 0 and item[key] == sorted_list[i - 1][key]:
            item["rank"] = ranked[-1]["rank"]  # Same rank for ties
        else:
            item["rank"] = i + 1
        ranked.append(item)
    return ranked


def compute_weekly_scores(week_start: str, week_end: str) -> list[dict]:
    """Compute combined scores for a week. Returns sorted list."""
    totals = get_weekly_totals(week_start, week_end)
    if not totals:
        return []

    # Rank by steps (highest = rank 1)
    steps_ranked = rank_users(
        [dict(t) for t in totals], "total_steps", ascending=False
    )
    steps_map = {r["telegram_id"]: r["rank"] for r in steps_ranked}

    # Rank by flights (highest = rank 1)
    flights_ranked = rank_users(
        [dict(t) for t in totals], "total_flights", ascending=False
    )
    flights_map = {r["telegram_id"]: r["rank"] for r in flights_ranked}

    # Compute combined score
    results = []
    for t in totals:
        uid = t["telegram_id"]
        steps_rank = steps_map.get(uid, 4)
        flights_rank = flights_map.get(uid, 4)
        steps_pts = POINTS.get(steps_rank, 1)
        flights_pts = POINTS.get(flights_rank, 1)
        combined = steps_pts + flights_pts

        results.append(
            {
                "telegram_id": uid,
                "display_name": t["display_name"],
                "total_steps": t["total_steps"],
                "total_flights": t["total_flights"],
                "days_logged": t["days_logged"],
                "steps_rank": steps_rank,
                "flights_rank": flights_rank,
                "steps_pts": steps_pts,
                "flights_pts": flights_pts,
                "combined_score": combined,
            }
        )

    results.sort(key=lambda x: x["combined_score"], reverse=True)
    return results


def compute_monthly_standings() -> list[dict]:
    """Compute monthly standings from weekly results."""
    month_start, month_end = get_current_month_range()
    weeks = get_weeks_in_month(month_start, month_end)

    users = get_all_users()
    if not users:
        return []

    # Track per-user: weekly wins, cumulative score
    standings = {
        u["telegram_id"]: {
            "telegram_id": u["telegram_id"],
            "display_name": u["display_name"],
            "weekly_wins": 0,
            "cumulative_score": 0,
            "total_steps": 0,
            "total_flights": 0,
        }
        for u in users
    }

    for ws, we in weeks:
        scores = compute_weekly_scores(ws, we)
        if not scores:
            continue

        # Find winner(s) of this week
        max_score = scores[0]["combined_score"] if scores else 0
        for s in scores:
            uid = s["telegram_id"]
            if uid in standings:
                standings[uid]["cumulative_score"] += s["combined_score"]
                standings[uid]["total_steps"] += s["total_steps"]
                standings[uid]["total_flights"] += s["total_flights"]
                if s["combined_score"] == max_score:
                    standings[uid]["weekly_wins"] += 1

    result = list(standings.values())
    # Sort by weekly wins desc, then cumulative score desc
    result.sort(key=lambda x: (x["weekly_wins"], x["cumulative_score"]), reverse=True)
    return result
