"""Standalone background worker; do not start this from the FastAPI app."""
import logging

from apscheduler.schedulers.blocking import BlockingScheduler

from app.db import SessionLocal
from app.jobs.publish_due import publish_due_posts
from app.jobs.process_webhooks import process_received_webhooks
from app.jobs.token_refresh import refresh_expiring_tokens

log = logging.getLogger("estorebuddy.worker")


def run_token_refresh() -> None:
    """Run one refresh pass with a dedicated database session."""
    db = SessionLocal()
    try:
        summary = refresh_expiring_tokens(db)
        log.info("Instagram token refresh summary: %s", summary)
    except Exception as e:
        log.error("Instagram token refresh job failed (%s).", type(e).__name__)
    finally:
        db.close()


def run_publish_due() -> None:
    """Publish due posts with a dedicated database session."""
    db = SessionLocal()
    try:
        summary = publish_due_posts(db)
        log.info("Due post publishing summary: %s", summary)
    except Exception as e:
        log.error("Due post publishing job failed (%s).", type(e).__name__)
    finally:
        db.close()


def run_process_webhooks() -> None:
    """Generate and post replies for received Instagram comment events."""
    db = SessionLocal()
    try:
        summary = process_received_webhooks(db)
        log.info("Instagram comment reply summary: %s", summary)
    except Exception as e:
        log.error("Instagram comment reply job failed (%s).", type(e).__name__)
    finally:
        db.close()


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(name)s %(levelname)s %(message)s",
    )
    scheduler = BlockingScheduler(timezone="Africa/Nairobi")
    # Additional recurring background tasks can be registered with another add_job call.
    scheduler.add_job(
        run_token_refresh,
        trigger="cron",
        hour=3,
        minute=0,
        id="instagram_token_refresh",
        max_instances=1,
        coalesce=True,
        misfire_grace_time=3600,
    )
    scheduler.add_job(
        run_publish_due,
        trigger="interval",
        minutes=1,
        id="publish_due_posts",
        max_instances=1,
        coalesce=True,
        misfire_grace_time=60,
    )
    scheduler.add_job(
        run_process_webhooks,
        trigger="interval",
        seconds=15,
        id="process_instagram_webhooks",
        max_instances=1,
        coalesce=True,
        misfire_grace_time=60,
    )

    log.info("Running initial Instagram token refresh.")
    run_token_refresh()
    log.info(
        "Worker started; token refresh is daily at 03:00 Africa/Nairobi, "
        "due posts run every minute, and webhook replies run every 15 seconds."
    )
    scheduler.start()


if __name__ == "__main__":
    main()
