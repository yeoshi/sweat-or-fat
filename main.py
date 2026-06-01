import asyncio
import logging
import threading

import uvicorn
from telegram.ext import Application, CommandHandler

from config import TELEGRAM_BOT_TOKEN, API_PORT
from database import init_db
from handlers import (
    start_command,
    help_command,
    leaderboard_command,
    monthly_command,
    mystats_command,
    debt_command,
    paid_command,
)
from scheduler import register_scheduled_jobs
from webhook import app as fastapi_app, set_bot_app

# Logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)


def run_webhook_server():
    """Run FastAPI webhook in a separate thread."""
    uvicorn.run(fastapi_app, host="0.0.0.0", port=API_PORT, log_level="info")


def main():
    # Init database
    init_db()
    logger.info("Database initialized")

    if not TELEGRAM_BOT_TOKEN:
        logger.error("TELEGRAM_BOT_TOKEN not set! Add it to your .env file.")
        return

    # Build bot application
    bot_app = (
        Application.builder()
        .token(TELEGRAM_BOT_TOKEN)
        .build()
    )

    # Register command handlers
    bot_app.add_handler(CommandHandler("start", start_command))
    bot_app.add_handler(CommandHandler("help", help_command))
    bot_app.add_handler(CommandHandler("leaderboard", leaderboard_command))
    bot_app.add_handler(CommandHandler("monthly", monthly_command))
    bot_app.add_handler(CommandHandler("mystats", mystats_command))
    bot_app.add_handler(CommandHandler("debt", debt_command))
    bot_app.add_handler(CommandHandler("paid", paid_command))

    # Register scheduled jobs
    register_scheduled_jobs(bot_app)
    logger.info("Scheduled jobs registered")

    # Share bot app with webhook so it can send confirmations
    set_bot_app(bot_app)

    # Run FastAPI webhook server in background thread
    webhook_thread = threading.Thread(target=run_webhook_server, daemon=True)
    webhook_thread.start()
    logger.info(f"Webhook server starting on port {API_PORT}")

    # Run bot (blocking - uses polling)
    logger.info("Starting Sweat or Fat bot...")
    bot_app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
