import logging
from datetime import date, timedelta
from telegram.ext import Application
from telegram.constants import ParseMode

import database as db
import messages as msg
from scoring import (
    compute_weekly_scores,
    compute_monthly_standings,
    get_current_week_range,
    get_current_month_range,
)
from config import GROUP_CHAT_ID

logger = logging.getLogger(__name__)


async def send_to_group(app: Application, text: str):
    """Send a message to the group chat."""
    if not GROUP_CHAT_ID:
        logger.warning("GROUP_CHAT_ID not set, skipping message")
        return
    try:
        await app.bot.send_message(
            chat_id=GROUP_CHAT_ID,
            text=text,
            parse_mode=ParseMode.MARKDOWN,
        )
    except Exception as e:
        logger.error(f"Failed to send message to group: {e}")


# ─── Daily reminder at 9pm SGT ───


async def daily_reminder(context):
    """Remind users who haven't logged today."""
    today = date.today().isoformat()
    logged = db.get_users_who_logged_today(today)
    all_users = db.get_all_users()

    missing = [u["display_name"] for u in all_users if u["telegram_id"] not in logged]
    if not missing:
        return  # Everyone logged, no need to nag

    text = msg.format_daily_reminder(missing)
    await send_to_group(context.application, text)


# ─── Mid-week update: Wednesday 12pm ───


async def midweek_update(context):
    """Post mid-week standings."""
    week_start, week_end = get_current_week_range()
    scores = compute_weekly_scores(week_start, week_end)
    if not scores:
        return

    text = "📊 *Mid-Week Check-in*\n\n" + msg.format_leaderboard(
        scores, week_start, week_end
    )
    text += "\n\n_Half the week done — keep pushing!_"
    await send_to_group(context.application, text)


# ─── Sunday 9pm: Weekly summary ───


async def weekly_summary(context):
    """Post end-of-week summary with winner and lowest scorer."""
    week_start, week_end = get_current_week_range()
    scores = compute_weekly_scores(week_start, week_end)
    if not scores:
        return

    text = msg.format_weekly_summary(scores, week_start, week_end)
    await send_to_group(context.application, text)


# ─── 15th of month: Mid-month update ───


async def midmonth_update(context):
    """Post mid-month progression."""
    standings = compute_monthly_standings()
    month_name = date.today().strftime("%B %Y")
    text = msg.format_monthly_standings(standings, month_name)
    text = text.replace("Monthly Standings", "Mid-Month Check-in")
    await send_to_group(context.application, text)


# ─── 1st of month: End-of-month results ───


async def end_of_month_results(context):
    """Post final monthly results and assign debt."""
    # We need LAST month's data
    today = date.today()
    if today.month == 1:
        last_month_start = today.replace(year=today.year - 1, month=12, day=1)
    else:
        last_month_start = today.replace(month=today.month - 1, day=1)
    last_month_end = today.replace(day=1) - timedelta(days=1)
    month_name = last_month_start.strftime("%B %Y")

    # Compute standings for last month
    # We need to temporarily compute for the date range
    from scoring import get_weeks_in_month, compute_weekly_scores as cws

    weeks = get_weeks_in_month(last_month_start.isoformat(), last_month_end.isoformat())
    users = db.get_all_users()
    if not users:
        return

    standings_map = {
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
        scores = cws(ws, we)
        if not scores:
            continue
        max_score = scores[0]["combined_score"]
        for s in scores:
            uid = s["telegram_id"]
            if uid in standings_map:
                standings_map[uid]["cumulative_score"] += s["combined_score"]
                standings_map[uid]["total_steps"] += s["total_steps"]
                standings_map[uid]["total_flights"] += s["total_flights"]
                if s["combined_score"] == max_score:
                    standings_map[uid]["weekly_wins"] += 1

    standings = sorted(
        standings_map.values(),
        key=lambda x: (x["weekly_wins"], x["cumulative_score"]),
        reverse=True,
    )

    if not standings:
        return

    text = msg.format_end_of_month(standings, month_name)
    await send_to_group(context.application, text)

    # Create debt for the monthly loser
    loser = standings[-1]
    db.add_debt(loser["telegram_id"], last_month_start.isoformat())
    logger.info(f"Debt created for {loser['display_name']} for {month_name}")


def register_scheduled_jobs(app: Application):
    """Register all scheduled jobs with the bot's job queue."""
    job_queue = app.job_queue

    # Daily reminder at 9pm SGT (13:00 UTC)
    from datetime import time as dtime
    import pytz

    sgt = pytz.timezone("Asia/Singapore")

    job_queue.run_daily(
        daily_reminder,
        time=dtime(hour=21, minute=0, tzinfo=sgt),
        name="daily_reminder",
    )

    # Mid-week update: Wednesday 12pm SGT
    job_queue.run_daily(
        midweek_update,
        time=dtime(hour=12, minute=0, tzinfo=sgt),
        days=(2,),  # Wednesday = 2
        name="midweek_update",
    )

    # Weekly summary: Sunday 9pm SGT
    job_queue.run_daily(
        weekly_summary,
        time=dtime(hour=21, minute=0, tzinfo=sgt),
        days=(6,),  # Sunday = 6
        name="weekly_summary",
    )

    # Mid-month update: 15th at 12pm SGT
    job_queue.run_daily(
        _midmonth_check,
        time=dtime(hour=12, minute=0, tzinfo=sgt),
        name="midmonth_check",
    )

    # End of month: 1st at 10am SGT
    job_queue.run_daily(
        _end_of_month_check,
        time=dtime(hour=10, minute=0, tzinfo=sgt),
        name="end_of_month_check",
    )

    logger.info("All scheduled jobs registered")


async def _midmonth_check(context):
    """Only fires on the 15th."""
    if date.today().day == 15:
        await midmonth_update(context)


async def _end_of_month_check(context):
    """Only fires on the 1st."""
    if date.today().day == 1:
        await end_of_month_results(context)
