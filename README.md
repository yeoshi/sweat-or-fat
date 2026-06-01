# 🏃 Sweat or Fat

A Telegram bot for competitive step & stair climbing among friends. Automatically logs steps and flights climbed from Apple Health via iOS Shortcuts.

**Players:** Yeo Shi, Singhi, Rose, Gideon

## How It Works

1. iOS Shortcut auto-runs at 11pm daily → reads Apple Health → sends data to bot
2. Bot tracks steps and flights climbed per day
3. Weekly leaderboard with combined scoring (steps + flights)
4. Monthly loser pays for a group meal 💸

## Quick Setup

### 1. Create the Telegram Bot

1. Open Telegram, search for **@BotFather**
2. Send `/newbot` and follow the prompts
3. Name it something like `Sweat or Fat Bot` / username `SweatOrFatBot`
4. Copy the bot token

### 2. Get the Group Chat ID

1. Add the bot to your friend group chat
2. Send any message in the group
3. Visit: `https://api.telegram.org/bot<YOUR_TOKEN>/getUpdates`
4. Find `"chat":{"id":-XXXXXXXXX}` — the negative number is your group chat ID

### 3. Deploy the Bot

```bash
# Clone / download the project
cd sweat-or-fat

# Copy and fill in environment variables
cp .env.example .env
# Edit .env with your bot token, group chat ID, and webhook secret

# Install dependencies
pip install -r requirements.txt

# Run
python main.py
```

The bot runs two services:
- **Telegram bot** (polling mode) — handles commands
- **Webhook API** (port 8000) — receives iOS Shortcut data

### 4. Deploy to a Server

For the bot to run 24/7, deploy to one of these (all have free tiers):

- **Railway** — `railway up`
- **Render** — Connect your GitHub repo, set environment variables
- **Fly.io** — `fly launch`

Make sure port 8000 is exposed for the webhook endpoint.

---

## iOS Shortcut Setup (Per User)

Each of the 4 players needs to set this up once on their iPhone.

### Create the Shortcut

1. Open the **Shortcuts** app on your iPhone
2. Tap **+** to create a new Shortcut
3. Name it: `Sweat or Fat`
4. Add these actions in order:

**Action 1: Find Health Samples**
- Type: Steps
- Starting Date: Start of Today
- Ending Date: Now
- Group By: Day

**Action 2: Get variable**
- Get `Sum` from Health Samples (this gives total steps)

**Action 3: Set Variable**
- Name: `mySteps`
- To: `Sum` from previous action

**Action 4: Find Health Samples**
- Type: Flights Climbed
- Starting Date: Start of Today
- Ending Date: Now
- Group By: Day

**Action 5: Get variable**
- Get `Sum` from Health Samples

**Action 6: Set Variable**
- Name: `myFlights`
- To: `Sum` from previous action

**Action 7: Get Contents of URL**
- URL: `https://YOUR-SERVER-URL/log`
- Method: POST
- Headers:
  - `Content-Type`: `application/json`
  - `Authorization`: `Bearer YOUR_WEBHOOK_SECRET`
- Request Body (JSON):
  ```json
  {
    "user_id": "YOUR_TELEGRAM_USER_ID",
    "steps": mySteps,
    "flights": myFlights,
    "source": "healthkit"
  }
  ```

> **Finding your Telegram User ID:** Send a message to @userinfobot on Telegram. It'll reply with your numeric user ID.

### Set Up Auto-Run at 11pm

1. Go to **Shortcuts → Automation** tab
2. Tap **+** → **Time of Day**
3. Set to **11:00 PM**, repeat **Daily**
4. Choose: **Run Immediately** (not "Ask Before Running")
5. Action: **Run Shortcut** → select `Sweat or Fat`

That's it! Every night at 11pm, your steps and flights get sent automatically.

---

## Bot Commands

| Command | What it does |
|---|---|
| `/start` | Register yourself in the competition |
| `/leaderboard` | Show this week's standings |
| `/monthly` | Monthly progression and running scores |
| `/mystats` | Your personal trends (last 4 weeks) |
| `/debt` | Who owes meals |
| `/paid` | Reply to someone's message with /paid to settle their debt |
| `/help` | List all commands |

## Scoring

- **Steps**: 1st = 4pts, 2nd = 3pts, 3rd = 2pts, 4th = 1pt
- **Flights**: 1st = 4pts, 2nd = 3pts, 3rd = 2pts, 4th = 1pt
- **Combined**: Max 8pts/week
- **Weekly winner**: Highest combined score
- **Monthly champion**: Most weekly wins (tiebreak: cumulative score)
- **Monthly loser**: Owes the group a meal 🍕

## Automated Messages

| When | What |
|---|---|
| Daily 9pm | Reminder for anyone who hasn't logged |
| Wednesday 12pm | Mid-week standings |
| Sunday 9pm | Weekly summary + winner + lowest scorer callout |
| 15th of month | Mid-month progression |
| 1st of month | Final monthly results + debt assignment |

## API Endpoint

```
POST /log
Authorization: Bearer <WEBHOOK_SECRET>
Content-Type: application/json

{
  "user_id": "123456789",
  "steps": 8432,
  "flights": 12,
  "date": "2026-06-01",    // optional, defaults to today
  "source": "healthkit"
}
```

## Project Structure

```
sweat-or-fat/
├── main.py          # Entry point — runs bot + webhook
├── config.py        # Environment config
├── database.py      # SQLite DB operations
├── handlers.py      # Telegram command handlers
├── webhook.py       # FastAPI webhook for iOS Shortcut
├── scoring.py       # Leaderboard & scoring logic
├── scheduler.py     # Automated scheduled messages
├── messages.py      # Message formatting templates
├── requirements.txt
├── .env.example
└── README.md
```
