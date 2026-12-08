"""Generate and publish replies for received Instagram comment webhooks."""
import argparse
import logging
from datetime import datetime, timedelta, timezone
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import instagram
from app.db import SessionLocal
from app.models import SocialAccount, WebhookEvent
from app.security import decrypt
from app.services.ai_replies import ReplyGenerationError, generate_comment_reply_draft
from app.services.availability import get_event_availability_context
from app.services.inbox_updates import notify_inbox_update

log = logging.getLogger("estorebuddy.process_webhooks")

MAX_EVENTS_PER_RUN = 10
STALE_AFTER = timedelta(minutes=10)
INTERRUPTED_ERROR = "Interrupted while replying. Check Instagram before retrying."
EXPIRED_TOKEN_ERROR = "Your Instagram connection expired. Reconnect Instagram."
UNCERTAIN_REPLY_ERROR = (
    "Instagram may have received this reply. Check the post before retrying."
)
UNEXPECTED_ERROR = "Reply processing failed. Check Instagram before retrying."


def _finish_event(
    db: Session,
    event_id: UUID,
    status: str,
    error: str | None = None,
    reply_id: str | None = None,
) -> bool:
    """Persist one terminal event state."""
    try:
        db.rollback()
        event = db.get(WebhookEvent, event_id)
        if event is None:
            return False
        event.status = status
        event.error = error
        event.processed_at = datetime.now(timezone.utc)
        if reply_id is not None:
            event.instagram_reply_id = reply_id
        if event.merchant_id is not None:
            notify_inbox_update(db, event.merchant_id)
        db.commit()
        return True
    except Exception:
        db.rollback()
        return False


def _claim_event(db: Session, event_id: UUID, now: datetime) -> WebhookEvent | None:
    """Lock and mark one received event as processing before external requests."""
    event = db.scalar(
        select(WebhookEvent)
        .where(
            WebhookEvent.event_id == event_id,
            WebhookEvent.status == "RECEIVED",
        )
        .with_for_update(skip_locked=True)
    )
    if event is None:
        return None
    event.status = "PROCESSING"
    event.processing_started_at = now
    if event.merchant_id is not None:
        notify_inbox_update(db, event.merchant_id)
    db.commit()
    return event


def _recover_stale_events(db: Session, now: datetime) -> int:
    cutoff = now - STALE_AFTER
    stale_ids = db.scalars(
        select(WebhookEvent.event_id)
        .where(
            WebhookEvent.status == "PROCESSING",
            WebhookEvent.processing_started_at < cutoff,
        )
        .with_for_update(skip_locked=True)
    ).all()
    db.rollback()

    recovered = 0
    for event_id in stale_ids:
        event = db.scalar(
            select(WebhookEvent)
            .where(
                WebhookEvent.event_id == event_id,
                WebhookEvent.status == "PROCESSING",
                WebhookEvent.processing_started_at < cutoff,
            )
            .with_for_update(skip_locked=True)
        )
        if event is None:
            db.rollback()
            continue
        event.status = "FAILED"
        event.error = INTERRUPTED_ERROR
        event.processed_at = now
        try:
            if event.merchant_id is not None:
                notify_inbox_update(db, event.merchant_id)
            db.commit()
            recovered += 1
            log.info("Webhook event %s recovered as failed.", event_id)
        except Exception:
            db.rollback()
            log.error("Webhook event %s recovery failed.", event_id)
    return recovered


def _process_claimed_event(db: Session, event: WebhookEvent) -> str:
    if event.field != "comments" or event.merchant_id is None:
        _finish_event(db, event.event_id, "IGNORED", "Not a mapped comment.")
        return "ignored"

    value = event.raw_payload.get("value")
    if not isinstance(value, dict):
        _finish_event(db, event.event_id, "IGNORED", "Comment data is unavailable.")
        return "ignored"

    comment_id = value.get("id")
    author = value.get("from")
    author_id = author.get("id") if isinstance(author, dict) else None
    if not isinstance(comment_id, (str, int)) or not isinstance(author_id, (str, int)):
        _finish_event(db, event.event_id, "IGNORED", "Comment identity is unavailable.")
        return "ignored"

    account = db.scalar(
        select(SocialAccount).where(
            SocialAccount.channel == "instagram",
            SocialAccount.merchant_id == event.merchant_id,
            SocialAccount.external_id == event.ig_account_id,
        )
    )
    if account is None:
        _finish_event(db, event.event_id, "IGNORED", "Instagram account is unavailable.")
        return "ignored"

    if str(author_id) == account.external_id:
        _finish_event(db, event.event_id, "IGNORED", "Comment was posted by this account.")
        return "ignored"

    if account.token_expires_at <= datetime.now(timezone.utc):
        _finish_event(db, event.event_id, "FAILED", EXPIRED_TOKEN_ERROR)
        return "failed"

    if get_event_availability_context(db, event) is None:
        _finish_event(db, event.event_id, "IGNORED", "Comment is not linked to a product.")
        return "ignored"

    try:
        draft = generate_comment_reply_draft(db, event)
    except ReplyGenerationError as e:
        _finish_event(db, event.event_id, "FAILED", str(e))
        return "failed"

    if draft is None:
        _finish_event(db, event.event_id, "IGNORED", "Comment is outside product question scope.")
        return "ignored"

    event.reply_text = draft
    db.commit()

    try:
        reply_id = instagram.reply_to_comment(
            str(comment_id),
            decrypt(account.access_token_enc),
            draft,
        )
    except instagram.InstagramError:
        _finish_event(db, event.event_id, "FAILED", UNCERTAIN_REPLY_ERROR)
        return "failed (reply status uncertain)"

    if not _finish_event(db, event.event_id, "PROCESSED", reply_id=reply_id):
        return "failed (could not save reply result)"
    return "replied"


def process_received_webhooks(db: Session, dry_run: bool = False) -> dict:
    """Process a bounded batch of received webhook events."""
    now = datetime.now(timezone.utc)
    counts = {
        "due": 0,
        "replied": 0,
        "ignored": 0,
        "failed": 0,
        "recovered": 0,
    }

    if dry_run:
        counts["due"] = len(
            db.scalars(
                select(WebhookEvent.event_id)
                .where(WebhookEvent.status == "RECEIVED")
                .order_by(WebhookEvent.received_at)
                .limit(MAX_EVENTS_PER_RUN)
            ).all()
        )
        return counts

    counts["recovered"] = _recover_stale_events(db, now)
    due_ids = db.scalars(
        select(WebhookEvent.event_id)
        .where(WebhookEvent.status == "RECEIVED")
        .order_by(WebhookEvent.received_at)
        .limit(MAX_EVENTS_PER_RUN)
        .with_for_update(skip_locked=True)
    ).all()
    counts["due"] = len(due_ids)
    db.rollback()

    for event_id in due_ids:
        try:
            event = _claim_event(db, event_id, datetime.now(timezone.utc))
        except Exception:
            db.rollback()
            counts["failed"] += 1
            log.error("Webhook event %s failed to claim.", event_id)
            continue
        if event is None:
            continue

        error_type = None
        try:
            outcome = _process_claimed_event(db, event)
        except Exception as e:
            _finish_event(db, event_id, "FAILED", UNEXPECTED_ERROR)
            outcome = "failed"
            error_type = type(e).__name__

        if outcome == "replied":
            counts["replied"] += 1
        elif outcome.startswith("ignored"):
            counts["ignored"] += 1
        elif outcome.startswith("failed"):
            counts["failed"] += 1
        if error_type:
            log.error(
                "Webhook event %s outcome=%s error_type=%s.",
                event_id,
                outcome,
                error_type,
            )
        else:
            log.info("Webhook event %s outcome=%s.", event_id, outcome)

    return counts


def main() -> None:
    parser = argparse.ArgumentParser(description="Process received Instagram comment webhooks.")
    parser.add_argument("--dry-run", action="store_true", help="Count received events without changes.")
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(name)s %(levelname)s %(message)s",
    )
    db = SessionLocal()
    try:
        summary = process_received_webhooks(db, dry_run=args.dry_run)
    finally:
        db.close()
    print(summary)


if __name__ == "__main__":
    main()
