"""Notification senders for Discord, Slack, and Telegram."""

import logging
from datetime import datetime, timezone
from typing import Any

import requests

logger = logging.getLogger(__name__)

SENTIMENT_COLORS = {
    "urgent": 0xFF0000,   # red
    "positive": 0x00FF00, # green
    "neutral": 0x808080,  # gray
}

SENTIMENT_LABELS = {
    "urgent": "URGENT / Negative",
    "positive": "Positive",
    "neutral": "Neutral",
}


def send_discord(webhook_url: str, post: dict[str, Any], sentiment: str) -> bool:
    """Send a Discord webhook embed for a Reddit mention."""
    if not webhook_url:
        logger.warning("Discord webhook URL not configured, skipping")
        return False

    color = SENTIMENT_COLORS.get(sentiment, 0x808080)
    label = SENTIMENT_LABELS.get(sentiment, "Neutral")

    embed = {
        "title": f"Reddit Mention: {post.get('title', 'N/A')[:200]}",
        "url": post.get("permalink", ""),
        "color": color,
        "fields": [
            {"name": "Subreddit", "value": f"r/{post.get('subreddit', '?')}", "inline": True},
            {"name": "Author", "value": f"u/{post.get('author', '?')}", "inline": True},
            {"name": "Type", "value": post.get("post_type", "?"), "inline": True},
            {"name": "Keyword", "value": post.get("matched_keyword", "?"), "inline": True},
            {"name": "Sentiment", "value": label, "inline": True},
            {"name": "Content", "value": (post.get("body_snippet", "") or "No text content")[:300]},
        ],
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

    payload = {"embeds": [embed]}

    try:
        resp = requests.post(webhook_url, json=payload, timeout=10)
        if resp.status_code == 204:
            logger.info("Discord notification sent for %s", post.get("post_id"))
            return True
        logger.warning("Discord returned status %d: %s", resp.status_code, resp.text[:200])
        return False
    except requests.RequestException as exc:
        logger.error("Failed to send Discord notification: %s", exc)
        return False


def send_slack(webhook_url: str, post: dict[str, Any], sentiment: str) -> bool:
    """Send a Slack webhook message using Block Kit."""
    if not webhook_url:
        logger.warning("Slack webhook URL not configured, skipping")
        return False

    label = SENTIMENT_LABELS.get(sentiment, "Neutral")
    snippet = (post.get("body_snippet", "") or "No text content")[:300]

    blocks = [
        {
            "type": "header",
            "text": {"type": "plain_text", "text": f"Reddit Mention: {post.get('title', 'N/A')[:140]}"},
        },
        {
            "type": "section",
            "fields": [
                {"type": "mrkdwn", "text": f"*Subreddit:* r/{post.get('subreddit', '?')}"},
                {"type": "mrkdwn", "text": f"*Author:* u/{post.get('author', '?')}"},
                {"type": "mrkdwn", "text": f"*Type:* {post.get('post_type', '?')}"},
                {"type": "mrkdwn", "text": f"*Keyword:* {post.get('matched_keyword', '?')}"},
                {"type": "mrkdwn", "text": f"*Sentiment:* {label}"},
            ],
        },
        {
            "type": "section",
            "text": {"type": "mrkdwn", "text": f"```{snippet}```"},
        },
        {
            "type": "actions",
            "elements": [
                {
                    "type": "button",
                    "text": {"type": "plain_text", "text": "View on Reddit"},
                    "url": post.get("permalink", ""),
                },
            ],
        },
    ]

    payload = {"blocks": blocks}

    try:
        resp = requests.post(webhook_url, json=payload, timeout=10)
        if resp.status_code == 200:
            logger.info("Slack notification sent for %s", post.get("post_id"))
            return True
        logger.warning("Slack returned status %d: %s", resp.status_code, resp.text[:200])
        return False
    except requests.RequestException as exc:
        logger.error("Failed to send Slack notification: %s", exc)
        return False


def send_telegram(bot_token: str, chat_id: str, post: dict[str, Any], sentiment: str) -> bool:
    """Send a Telegram bot message."""
    if not bot_token or not chat_id:
        logger.warning("Telegram credentials not configured, skipping")
        return False

    label = SENTIMENT_LABELS.get(sentiment, "Neutral")
    snippet = (post.get("body_snippet", "") or "No text content")[:300]

    text = (
        f"<b>Reddit Mention</b>\n"
        f"<b>Title:</b> {post.get('title', 'N/A')[:200]}\n"
        f"<b>Subreddit:</b> r/{post.get('subreddit', '?')}\n"
        f"<b>Author:</b> u/{post.get('author', '?')}\n"
        f"<b>Type:</b> {post.get('post_type', '?')}\n"
        f"<b>Keyword:</b> {post.get('matched_keyword', '?')}\n"
        f"<b>Sentiment:</b> {label}\n\n"
        f"<pre>{snippet}</pre>\n\n"
        f"<a href=\"{post.get('permalink', '')}\">View on Reddit</a>"
    )

    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    payload = {"chat_id": chat_id, "text": text, "parse_mode": "HTML"}

    try:
        resp = requests.post(url, json=payload, timeout=10)
        data = resp.json()
        if data.get("ok"):
            logger.info("Telegram notification sent for %s", post.get("post_id"))
            return True
        logger.warning("Telegram error: %s", data.get("description", "unknown"))
        return False
    except requests.RequestException as exc:
        logger.error("Failed to send Telegram notification: %s", exc)
        return False


def notify(post: dict[str, Any], sentiment: str, config: dict[str, Any]) -> None:
    """Send notifications through all enabled channels."""
    notif_config = config.get("notifications", {})

    # Discord
    discord_cfg = notif_config.get("discord", {})
    if discord_cfg.get("enabled"):
        webhook_url = discord_cfg.get("webhook_url", "")
        send_discord(webhook_url, post, sentiment)

    # Slack
    slack_cfg = notif_config.get("slack", {})
    if slack_cfg.get("enabled"):
        webhook_url = slack_cfg.get("webhook_url", "")
        send_slack(webhook_url, post, sentiment)

    # Telegram
    telegram_cfg = notif_config.get("telegram", {})
    if telegram_cfg.get("enabled"):
        bot_token = telegram_cfg.get("bot_token", "")
        chat_id = telegram_cfg.get("chat_id", "")
        send_telegram(bot_token, chat_id, post, sentiment)
