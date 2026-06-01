import logging
from datetime import date
from typing import Optional
from fastapi import FastAPI, HTTPException, Header
from pydantic import BaseModel

import database as db
from config import WEBHOOK_SECRET, GROUP_CHAT_ID

logger = logging.getLogger(__name__)

app = FastAPI(title="Sweat or Fat Webhook")

# Will be set by main.py after bot is initialized
_bot_app = None


def set_bot_app(bot_app):
    global _bot_app
    _bot_app = bot_app


class LogPayload(BaseModel):
    user_id: str  # Telegram user ID
    steps: int = 0
    flights: int = 0
    date: Optional[str] = None  # ISO format, defaults to today
    source: str = "healthkit"


@app.get("/health")
async def health():
    return {"status": "ok", "service": "sweat-or-fat"}


@app.post("/log")
async def log_data(
    payload: LogPayload,
    authorization: str = Header(default=""),
):
    # Simple auth check
    if authorization != f"Bearer {WEBHOOK_SECRET}":
        raise HTTPException(status_code=401, detail="Invalid secret")

    # Validate user exists
    user = db.get_user(payload.user_id)
    if not user:
        raise HTTPException(
            status_code=404,
            detail=f"User {payload.user_id} not registered. Send /start in the group chat first.",
        )

    # Default to today SGT
    log_date = payload.date or date.today().isoformat()

    # Save to DB
    record = db.log_daily(
        telegram_id=payload.user_id,
        log_date=log_date,
        steps=payload.steps,
        flights=payload.flights,
    )

    logger.info(
        f"Logged for {user['display_name']}: {payload.steps} steps, {payload.flights} flights on {log_date}"
    )

    # Send confirmation to group chat
    if _bot_app and GROUP_CHAT_ID:
        try:
            confirmation = (
                f"✅ {user['display_name']} logged: "
                f"{payload.steps:,} steps, {payload.flights} flights"
            )
            await _bot_app.bot.send_message(
                chat_id=GROUP_CHAT_ID, text=confirmation
            )
        except Exception as e:
            logger.error(f"Failed to send confirmation to group: {e}")

    return {
        "status": "ok",
        "user": user["display_name"],
        "date": log_date,
        "steps": payload.steps,
        "flights": payload.flights,
    }
