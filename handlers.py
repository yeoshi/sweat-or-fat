from datetime import date
from telegram import Update
from telegram.ext import ContextTypes
from telegram.constants import ParseMode

import database as db
import messages as msg
from scoring import (
    compute_weekly_scores,
    compute_monthly_standings,
    get_current_week_range,
)


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    telegram_id = str(user.id)
    display_name = user.first_name or user.username or "Unknown"

    is_new = db.register_user(telegram_id, display_name)
    if is_new:
        await update.message.reply_text(
            f"💪 Welcome to *Sweat or Fat*, {display_name}!\n\n"
            f"You're registered. Set up your iOS Shortcut to start logging steps and flights.\n"
            f"Use /help to see all commands.",
            parse_mode=ParseMode.MARKDOWN,
        )
    else:
        await update.message.reply_text(
            f"You're already registered, {display_name}! Use /help to see commands."
        )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (
        "🏃 *Sweat or Fat — Commands*\n\n"
        "/start — Register yourself\n"
        "/leaderboard — This week's standings\n"
        "/monthly — Monthly progression\n"
        "/mystats — Your personal trends\n"
        "/debt — Outstanding meal debts\n"
        "/paid @user — Mark a debt as settled\n"
        "/help — This message\n\n"
        "_Steps & flights are auto-logged via your iOS Shortcut at 11pm daily._"
    )
    await update.message.reply_text(text, parse_mode=ParseMode.MARKDOWN)


async def leaderboard_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    week_start, week_end = get_current_week_range()
    scores = compute_weekly_scores(week_start, week_end)
    text = msg.format_leaderboard(scores, week_start, week_end)
    await update.message.reply_text(text, parse_mode=ParseMode.MARKDOWN)


async def monthly_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    standings = compute_monthly_standings()
    month_name = date.today().strftime("%B %Y")
    text = msg.format_monthly_standings(standings, month_name)
    await update.message.reply_text(text, parse_mode=ParseMode.MARKDOWN)


async def mystats_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    telegram_id = str(user.id)
    db_user = db.get_user(telegram_id)

    if not db_user:
        await update.message.reply_text("You're not registered yet. Use /start first.")
        return

    stats = db.get_user_stats(telegram_id, num_weeks=4)
    text = msg.format_user_stats(db_user["display_name"], stats)
    await update.message.reply_text(text, parse_mode=ParseMode.MARKDOWN)


async def debt_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    debts = db.get_unsettled_debts()
    text = msg.format_debt_list(debts)
    await update.message.reply_text(text, parse_mode=ParseMode.MARKDOWN)


async def paid_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Usage: /paid @username or reply to a user's message with /paid"""
    # Try to get the target user from the message entities (mentions)
    if update.message.entities:
        for entity in update.message.entities:
            if entity.type == "text_mention":
                target_id = str(entity.user.id)
                settled = db.settle_debt(target_id)
                if settled:
                    await update.message.reply_text(
                        f"✅ Oldest debt for {entity.user.first_name} marked as paid!"
                    )
                else:
                    await update.message.reply_text(
                        f"{entity.user.first_name} has no outstanding debts."
                    )
                return

    # Try reply-to-message
    if update.message.reply_to_message:
        target = update.message.reply_to_message.from_user
        target_id = str(target.id)
        settled = db.settle_debt(target_id)
        if settled:
            await update.message.reply_text(
                f"✅ Oldest debt for {target.first_name} marked as paid!"
            )
        else:
            await update.message.reply_text(f"{target.first_name} has no outstanding debts.")
        return

    await update.message.reply_text(
        "Usage: Reply to someone's message with /paid, or use /paid @username"
    )
