"""Entry point for the FlooringInc Reddit Brand Monitor."""

import argparse
import logging
import os
import sys
import time
from pathlib import Path
from typing import Any

import schedule
import yaml
from dotenv import load_dotenv

from database import init_db, is_duplicate, insert_post, cleanup_old_entries
from scraper import create_reddit_client, run_search
from sentiment import analyze_sentiment
from notifier import notify

# ---------------------------------------------------------------------------
# Logging setup
# ---------------------------------------------------------------------------

def setup_logging() -> None:
    """Configure logging to console and monitor.log file."""
    log_format = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
    logging.basicConfig(
        level=logging.INFO,
        format=log_format,
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler("monitor.log", encoding="utf-8"),
        ],
    )

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Config helpers
# ---------------------------------------------------------------------------

def load_config(path: str = "config.yaml") -> dict[str, Any]:
    """Load the YAML config file and overlay .env values."""
    with open(path, "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)

    # Override notification secrets from environment variables
    notif = config.setdefault("notifications", {})

    discord_url = os.getenv("DISCORD_WEBHOOK_URL", "")
    if discord_url:
        notif.setdefault("discord", {})["webhook_url"] = discord_url

    slack_url = os.getenv("SLACK_WEBHOOK_URL", "")
    if slack_url:
        notif.setdefault("slack", {})["webhook_url"] = slack_url

    tg_token = os.getenv("TELEGRAM_BOT_TOKEN", "")
    tg_chat = os.getenv("TELEGRAM_CHAT_ID", "")
    if tg_token:
        notif.setdefault("telegram", {})["bot_token"] = tg_token
    if tg_chat:
        notif.setdefault("telegram", {})["chat_id"] = tg_chat

    return config


def get_all_keywords(config: dict[str, Any]) -> list[str]:
    """Flatten keyword groups from config into a single list."""
    kw_config = config.get("keywords", {})
    keywords: list[str] = []
    for group in kw_config.values():
        if isinstance(group, list):
            keywords.extend(group)
    return keywords

# ---------------------------------------------------------------------------
# Core monitor cycle
# ---------------------------------------------------------------------------

def run_monitor(config: dict[str, Any], backfill: bool = False) -> None:
    """Execute one monitoring cycle: search, deduplicate, alert."""
    logger.info("=== Monitor cycle starting ===")

    # Reddit client
    client_id = os.getenv("REDDIT_CLIENT_ID", "")
    client_secret = os.getenv("REDDIT_CLIENT_SECRET", "")
    user_agent = os.getenv("REDDIT_USER_AGENT", "FlooringIncMonitor/1.0")

    if not client_id or not client_secret:
        logger.error("REDDIT_CLIENT_ID and REDDIT_CLIENT_SECRET must be set in .env")
        return

    reddit = create_reddit_client(client_id, client_secret, user_agent)

    # Database
    db_path = config.get("database", {}).get("path", "seen_posts.db")
    conn = init_db(db_path)

    # Cleanup old entries
    cleanup_days = config.get("database", {}).get("cleanup_days", 30)
    cleanup_old_entries(conn, cleanup_days)

    # Search
    keywords = get_all_keywords(config)
    if not keywords:
        logger.warning("No keywords configured — nothing to search")
        conn.close()
        return

    reddit_config = config.get("reddit", {})
    results = run_search(reddit, keywords, reddit_config, backfill=backfill)

    # Deduplicate and notify
    new_count = 0
    for post in results:
        if is_duplicate(conn, post["post_id"]):
            continue

        sentiment = analyze_sentiment(
            f"{post.get('title', '')} {post.get('body_snippet', '')}"
        )
        insert_post(conn, post)
        new_count += 1

        logger.info(
            "NEW %s mention [%s] in r/%s by u/%s — %s",
            post["post_type"],
            sentiment,
            post.get("subreddit"),
            post.get("author"),
            post.get("title", "")[:80],
        )

        notify(post, sentiment, config)

    conn.close()
    logger.info("=== Cycle complete: %d total results, %d new mentions ===", len(results), new_count)

# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="FlooringInc Reddit Brand Monitor"
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="Run a single check then exit (no scheduling loop)",
    )
    parser.add_argument(
        "--backfill",
        action="store_true",
        help="Search the last 7 days instead of the default 48 hours",
    )
    parser.add_argument(
        "--interval",
        type=int,
        default=None,
        help="Override schedule interval in minutes",
    )
    return parser.parse_args()


def main() -> None:
    """Main entry point."""
    # Ensure working directory is the script's directory
    os.chdir(Path(__file__).resolve().parent)

    load_dotenv()
    setup_logging()

    args = parse_args()
    config = load_config()

    logger.info("FlooringInc Reddit Monitor starting")

    if args.once or args.backfill:
        run_monitor(config, backfill=args.backfill)
        return

    # Scheduled loop
    interval = args.interval or config.get("schedule", {}).get("interval_minutes", 60)
    logger.info("Scheduling monitor to run every %d minutes", interval)

    # Run immediately on start
    run_monitor(config)

    schedule.every(interval).minutes.do(run_monitor, config=config)

    try:
        while True:
            schedule.run_pending()
            time.sleep(30)
    except KeyboardInterrupt:
        logger.info("Monitor stopped by user")


if __name__ == "__main__":
    main()
