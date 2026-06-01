import os
from dotenv import load_dotenv

load_dotenv()

# Telegram
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
GROUP_CHAT_ID = int(os.getenv("GROUP_CHAT_ID", "0"))

# Webhook
WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET", "sweat-or-fat-secret-key")
API_PORT = int(os.getenv("API_PORT", "8000"))

# Timezone
TIMEZONE = "Asia/Singapore"

# Scoring
POINTS = {1: 4, 2: 3, 3: 2, 4: 1}  # rank -> points
