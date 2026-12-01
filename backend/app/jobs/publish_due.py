"""Publish scheduled Instagram posts that are due."""
import argparse
import logging
from datetime import datetime, timedelta, timezone
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.models import PublishedMedia, SocialAccount
from app.services.publishing import PublishError, publish_post

log = logging.getLogger("estorebuddy.publish_due")

# Meta's docs list 100 API-published posts per 24-hour moving period, so check it before release.
INSTAGRAM_DAILY_PUBLISH_LIMIT = 100
MAX_ATTEMPTS = 3
INTERRUPTED_ERROR = "Interrupted while publishing. Check Instagram before retrying."
EXPIRED_TOKEN_ERROR = "Your Instagram connection expired. Reconnect Instagram."
MISSING_ACCOUNT_ERROR = "Your Instagram account is unavailable. Reconnect Instagram."
PARTIAL_PUBLISH_ERROR = "Publishing may have partly succeeded. Check Instagram before retrying."
UNEXPECTED_ERROR = "An unexpected error occurred while publishing. Check Instagram before retrying."


def _claim_post(db: Session, post_id: UUID, now: datetime) -> PublishedMedia | None:
    """Lock and mark one still-due post as publishing before any network call."""
    post = db.scalar(
        select(PublishedMedia)
        .where(
            PublishedMedia.media_id == post_id,
            PublishedMedia.status == "SCHEDULED",
            PublishedMedia.scheduled_for <= now,
        )
        .with_for_update(skip_locked=True)
    )
    if post is None:
        return None

    post.status = "PUBLISHING"
    post.attempts += 1
    post.last_attempt_at = now
    db.commit()
    return post


def _mark_failed(db: Session, post_id: UUID, message: str) -> bool:
    """Persist a safe failure state after rolling back the current transaction."""
    try:
        db.rollback()
        post = db.get(PublishedMedia, post_id)
        if post is None:
            return False
        post.status = "FAILED"
        post.error = message
        db.commit()
        return True
    except Exception:
        db.rollback()
        return False


def _process_claimed_post(db: Session, post: PublishedMedia, now: datetime) -> str:
    account = db.get(SocialAccount, post.account_id)
    if account is None:
        post.status = "FAILED"
        post.error = MISSING_ACCOUNT_ERROR
        db.commit()
        return "failed (account missing)"

    if account.token_expires_at <= now:
        post.status = "FAILED"
        post.error = EXPIRED_TOKEN_ERROR
        db.commit()
        return "failed (token expired)"

    recent_count = db.scalar(
        select(func.count(PublishedMedia.media_id)).where(
            PublishedMedia.account_id == account.account_id,
            PublishedMedia.status == "PUBLISHED",
            PublishedMedia.published_at >= now - timedelta(hours=24),
            PublishedMedia.published_at <= now,
        )
    )
    if recent_count >= INSTAGRAM_DAILY_PUBLISH_LIMIT:
        post.status = "SCHEDULED"
        post.scheduled_for = now + timedelta(minutes=15)
        post.attempts -= 1
        db.commit()
        return "deferred (daily limit)"

    try:
        publish_post(db, post, account)
    except PublishError as e:
        if e.retryable and post.attempts < MAX_ATTEMPTS:
            delay = 5 if post.attempts == 1 else 15
            post.status = "SCHEDULED"
            post.scheduled_for = now + timedelta(minutes=delay)
            post.error = str(e)
            db.commit()
            return "retried"

        post.status = "FAILED"
        post.error = str(e) if e.retryable else PARTIAL_PUBLISH_ERROR
        db.commit()
        return "failed"

    db.commit()
    return "published"


def publish_due_posts(db: Session, dry_run: bool = False) -> dict:
    """Recover interrupted posts, then claim and publish up to ten due posts."""
    now = datetime.now(timezone.utc)
    counts = {
        "due": 0,
        "published": 0,
        "retried": 0,
        "failed": 0,
        "deferred": 0,
        "recovered": 0,
    }

    if dry_run:
        counts["due"] = len(
            db.scalars(
                select(PublishedMedia.media_id)
                .where(
                    PublishedMedia.status == "SCHEDULED",
                    PublishedMedia.scheduled_for <= now,
                )
                .order_by(PublishedMedia.scheduled_for)
                .limit(10)
            ).all()
        )
        return counts

    stale_posts = db.scalars(
        select(PublishedMedia)
        .where(
            PublishedMedia.status == "PUBLISHING",
            PublishedMedia.last_attempt_at < now - timedelta(minutes=10),
        )
        .with_for_update(skip_locked=True)
    ).all()
    for post in stale_posts:
        post_id = str(post.media_id)
        try:
            post.status = "FAILED"
            post.error = INTERRUPTED_ERROR
            db.commit()
            counts["recovered"] += 1
            log.info("Post %s recovered as failed (interrupted).", post_id)
        except Exception:
            db.rollback()
            log.error("Post %s recovery failed.", post_id)

    due_posts = db.scalars(
        select(PublishedMedia)
        .where(
            PublishedMedia.status == "SCHEDULED",
            PublishedMedia.scheduled_for <= now,
        )
        .order_by(PublishedMedia.scheduled_for)
        .limit(10)
        .with_for_update(skip_locked=True)
    ).all()
    post_ids = [post.media_id for post in due_posts]
    counts["due"] = len(post_ids)
    if post_ids:
        # Release the batch locks; each post is re-locked and committed individually below.
        db.rollback()

    for post_id in post_ids:
        post_key = str(post_id)
        try:
            post = _claim_post(db, post_id, datetime.now(timezone.utc))
        except Exception:
            db.rollback()
            counts["failed"] += 1
            log.error("Post %s failed to claim.", post_key)
            continue

        if post is None:
            log.info("Post %s skipped (claimed by another worker).", post_key)
            continue

        try:
            outcome = _process_claimed_post(db, post, datetime.now(timezone.utc))
        except Exception:
            if _mark_failed(db, post_id, UNEXPECTED_ERROR):
                outcome = "failed (unexpected error)"
            else:
                outcome = "failed (could not save outcome)"

        if outcome == "published":
            counts["published"] += 1
        elif outcome == "retried":
            counts["retried"] += 1
        elif outcome.startswith("deferred"):
            counts["deferred"] += 1
        elif outcome.startswith("failed"):
            counts["failed"] += 1

        log.info("Post %s %s.", post_key, outcome)

    return counts


def main() -> None:
    parser = argparse.ArgumentParser(description="Publish scheduled Instagram posts that are due.")
    parser.add_argument("--dry-run", action="store_true", help="Report due posts without changes.")
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(name)s %(levelname)s %(message)s",
    )
    db = SessionLocal()
    try:
        summary = publish_due_posts(db, dry_run=args.dry_run)
    finally:
        db.close()
    print(summary)


if __name__ == "__main__":
    main()
