"""Reddit search logic using PRAW."""

import logging
import time
from datetime import datetime, timedelta, timezone
from typing import Any

import praw
import prawcore.exceptions

logger = logging.getLogger(__name__)

# Seconds to sleep between keyword searches to respect rate limits
SEARCH_DELAY = 2


def create_reddit_client(client_id: str, client_secret: str, user_agent: str) -> praw.Reddit:
    """Create and return an authenticated Reddit instance."""
    reddit = praw.Reddit(
        client_id=client_id,
        client_secret=client_secret,
        user_agent=user_agent,
    )
    # Read-only mode — no login needed for searching
    reddit.read_only = True
    logger.info("Reddit client created (read-only)")
    return reddit


def _utc_cutoff(hours: int) -> float:
    """Return a UTC timestamp for N hours ago."""
    return (datetime.now(timezone.utc) - timedelta(hours=hours)).timestamp()


def search_submissions(
    reddit: praw.Reddit,
    keyword: str,
    subreddit_name: str,
    time_filter: str,
    limit: int,
    cutoff_hours: int,
) -> list[dict[str, Any]]:
    """Search Reddit submissions for a keyword and return matching posts."""
    results: list[dict[str, Any]] = []
    cutoff = _utc_cutoff(cutoff_hours)
    subreddit = reddit.subreddit(subreddit_name)

    try:
        for submission in subreddit.search(
            keyword, sort="new", time_filter=time_filter, limit=limit
        ):
            if submission.created_utc < cutoff:
                continue
            results.append({
                "post_id": submission.id,
                "post_type": "submission",
                "title": submission.title,
                "body_snippet": (submission.selftext or "")[:300],
                "author": str(submission.author) if submission.author else "[deleted]",
                "subreddit": str(submission.subreddit),
                "url": submission.url,
                "permalink": f"https://reddit.com{submission.permalink}",
                "matched_keyword": keyword,
                "created_utc": submission.created_utc,
            })
    except prawcore.exceptions.TooManyRequests:
        logger.warning("Rate limited searching submissions for '%s', will retry next cycle", keyword)
    except prawcore.exceptions.ResponseException as exc:
        logger.error("Reddit API error searching submissions for '%s': %s", keyword, exc)
    except Exception as exc:
        logger.error("Unexpected error searching submissions for '%s': %s", keyword, exc)

    return results


def search_comments(
    reddit: praw.Reddit,
    keyword: str,
    subreddit_name: str,
    limit: int,
    cutoff_hours: int,
) -> list[dict[str, Any]]:
    """Search Reddit comments for a keyword and return matching posts."""
    results: list[dict[str, Any]] = []
    cutoff = _utc_cutoff(cutoff_hours)
    subreddit = reddit.subreddit(subreddit_name)

    try:
        for comment in subreddit.comments(limit=limit):
            if comment.created_utc < cutoff:
                continue
            if keyword.lower() in (comment.body or "").lower():
                results.append({
                    "post_id": comment.id,
                    "post_type": "comment",
                    "title": getattr(comment, "link_title", "Comment"),
                    "body_snippet": (comment.body or "")[:300],
                    "author": str(comment.author) if comment.author else "[deleted]",
                    "subreddit": str(comment.subreddit),
                    "url": f"https://reddit.com{comment.permalink}",
                    "permalink": f"https://reddit.com{comment.permalink}",
                    "matched_keyword": keyword,
                    "created_utc": comment.created_utc,
                })
    except prawcore.exceptions.TooManyRequests:
        logger.warning("Rate limited searching comments for '%s', will retry next cycle", keyword)
    except prawcore.exceptions.ResponseException as exc:
        logger.error("Reddit API error searching comments for '%s': %s", keyword, exc)
    except Exception as exc:
        logger.error("Unexpected error searching comments for '%s': %s", keyword, exc)

    return results


def run_search(
    reddit: praw.Reddit,
    keywords: list[str],
    config: dict[str, Any],
    backfill: bool = False,
) -> list[dict[str, Any]]:
    """Run a full search across all keywords for both submissions and comments."""
    subreddit_name = config.get("search_subreddit", "all")
    time_filter = config.get("search_time_filter", "week")
    limit = config.get("results_per_keyword", 100)
    cutoff_hours = 168 if backfill else 48  # 7 days or 48 hours

    all_results: list[dict[str, Any]] = []

    for keyword in keywords:
        logger.info("Searching for keyword: '%s'", keyword)

        submissions = search_submissions(
            reddit, keyword, subreddit_name, time_filter, limit, cutoff_hours
        )
        all_results.extend(submissions)
        logger.info("  Found %d submissions for '%s'", len(submissions), keyword)

        time.sleep(SEARCH_DELAY)

        comments = search_comments(
            reddit, keyword, subreddit_name, limit, cutoff_hours
        )
        all_results.extend(comments)
        logger.info("  Found %d comments for '%s'", len(comments), keyword)

        time.sleep(SEARCH_DELAY)

    logger.info("Total results across all keywords: %d", len(all_results))
    return all_results
