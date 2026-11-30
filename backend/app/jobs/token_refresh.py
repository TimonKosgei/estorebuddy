"""Refresh Instagram tokens before they expire."""
import argparse
import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import instagram
from app.db import SessionLocal
from app.models import SocialAccount
from app.security import decrypt, encrypt

log = logging.getLogger("estorebuddy.token_refresh")


def refresh_expiring_tokens(
    db: Session, within_days: int = 30, force: bool = False, dry_run: bool = False
) -> dict:
    """Refresh eligible Instagram tokens independently, committing each account."""
    now = datetime.now(timezone.utc)
    cutoff = now + timedelta(days=within_days)
    # A token lives 60 days, so one expiring within 30 days is at least 30 days old.
    # That exceeds Meta's 24-hour minimum refresh age without needing another column.
    expired = db.scalars(
        select(SocialAccount)
        .where(
            SocialAccount.channel == "instagram",
            SocialAccount.token_expires_at <= now,
        )
        .order_by(SocialAccount.username)
    ).all()
    query = select(SocialAccount).where(
        SocialAccount.channel == "instagram",
        SocialAccount.token_expires_at > now,
    )
    if not force:
        query = query.where(SocialAccount.token_expires_at <= cutoff)
    accounts = db.scalars(query.order_by(SocialAccount.username)).all()

    for account in expired:
        days_expired = (now - account.token_expires_at).total_seconds() / 86400
        log.warning(
            "Instagram token for @%s expired %.1f days ago; the merchant must reconnect Instagram.",
            account.username,
            days_expired,
        )

    refreshed = 0
    failed = 0
    for account in accounts:
        username = account.username
        before_days = (account.token_expires_at - now).total_seconds() / 86400
        if dry_run:
            log.info(
                "Dry run: would refresh @%s (%.1f days left).",
                username,
                before_days,
            )
            continue

        try:
            token = decrypt(account.access_token_enc)
            new_token, new_expiry = instagram.refresh_long_lived(token)
            account.access_token_enc = encrypt(new_token)
            account.token_expires_at = new_expiry
            db.commit()
            refreshed += 1
            after_days = (new_expiry - datetime.now(timezone.utc)).total_seconds() / 86400
            log.info(
                "Refreshed @%s: %.1f days left before, %.1f days after.",
                username,
                before_days,
                after_days,
            )
        except instagram.InstagramError as e:
            db.rollback()
            failed += 1
            log.error("Could not refresh @%s (%.1f days left): %s", username, before_days, e)
        except Exception as e:
            db.rollback()
            failed += 1
            log.error(
                "Could not refresh @%s (%.1f days left): %s",
                username,
                before_days,
                type(e).__name__,
            )

    return {
        "checked": len(expired) + len(accounts),
        "refreshed": refreshed,
        "skipped_expired": len(expired),
        "failed": failed,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Refresh Instagram access tokens.")
    parser.add_argument("--dry-run", action="store_true", help="Report eligible accounts without changes.")
    parser.add_argument("--force", action="store_true", help="Refresh all unexpired Instagram tokens.")
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(name)s %(levelname)s %(message)s",
    )
    db = SessionLocal()
    try:
        summary = refresh_expiring_tokens(db, force=args.force, dry_run=args.dry_run)
    finally:
        db.close()
    print(summary)


if __name__ == "__main__":
    main()
