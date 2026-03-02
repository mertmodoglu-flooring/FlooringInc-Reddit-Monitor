# FlooringInc Reddit Brand Monitor

A Python tool that periodically searches Reddit for mentions of FlooringInc and sends alerts for new mentions via Discord, Slack, or Telegram.

## Setup

### 1. Install Dependencies

```bash
cd reddit-monitor
pip install -r requirements.txt
```

### 2. Create a Reddit App

1. Go to https://www.reddit.com/prefs/apps/
2. Click **"create another app..."** at the bottom
3. Fill in:
   - **name**: FlooringIncMonitor (or anything)
   - **type**: Select **script**
   - **redirect uri**: `http://localhost:8080`
4. Click **Create app**
5. Note down:
   - **client_id** — the string under the app name
   - **client_secret** — the secret shown

### 3. Set Up Discord Webhook (optional)

1. In your Discord server, go to **Server Settings > Integrations > Webhooks**
2. Click **New Webhook**, name it, choose a channel
3. Click **Copy Webhook URL**

### 4. Configure Environment

```bash
cp .env.example .env
```

Edit `.env` with your credentials:

```
REDDIT_CLIENT_ID=your_client_id
REDDIT_CLIENT_SECRET=your_client_secret
REDDIT_USER_AGENT=FlooringIncMonitor/1.0 (by u/your_username)
DISCORD_WEBHOOK_URL=https://discord.com/api/webhooks/...
```

### 5. Customize Keywords

Edit `config.yaml` to add or remove keywords:

```yaml
keywords:
  brand:
    - "FlooringInc"
    - "Flooring Inc"
  products:
    - "FlooringInc dance flooring"
```

## Usage

```bash
# Run on a schedule (default: every 60 minutes)
python main.py

# Run once and exit
python main.py --once

# Backfill the last 7 days
python main.py --backfill

# Custom interval (every 30 minutes)
python main.py --interval 30
```

## Notifications

Configure notification channels in `config.yaml`:

| Channel  | Config Key                    | Env Variable           |
|----------|-------------------------------|------------------------|
| Discord  | `notifications.discord`       | `DISCORD_WEBHOOK_URL`  |
| Slack    | `notifications.slack`         | `SLACK_WEBHOOK_URL`    |
| Telegram | `notifications.telegram`      | `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` |

Set `enabled: true` for each channel you want to use.

## Sentiment Detection

Posts are automatically tagged:

- **URGENT** (red) — contains words like "scam", "terrible", "refund", "broken"
- **Positive** (green) — contains words like "love", "amazing", "recommend"
- **Neutral** (gray) — everything else

## Cron Setup (optional)

To run via system cron instead of the built-in scheduler:

```bash
# Edit crontab
crontab -e

# Run every hour
0 * * * * cd /path/to/reddit-monitor && /path/to/python main.py --once >> /dev/null 2>&1
```

## Files

| File            | Description                              |
|-----------------|------------------------------------------|
| `main.py`       | Entry point, CLI args, scheduler loop    |
| `scraper.py`    | Reddit search logic using PRAW           |
| `database.py`   | SQLite operations                        |
| `notifier.py`   | Discord/Slack/Telegram notification senders |
| `sentiment.py`  | Keyword-based sentiment detection        |
| `config.yaml`   | Keywords, webhooks, schedule settings    |
| `seen_posts.db` | Auto-created SQLite database (gitignored)|
| `monitor.log`   | Log output (gitignored)                  |
