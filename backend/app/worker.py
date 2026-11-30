"""Standalone background worker; do not start this from the FastAPI app."""
import logging

from apscheduler.schedulers.blocking import BlockingScheduler

from app.db import SessionLocal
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

    log.info("Running initial Instagram token refresh.")
    run_token_refresh()
    log.info("Worker started; next daily token refresh is scheduled for 03:00 Africa/Nairobi.")
    scheduler.start()


if __name__ == "__main__":
    main()
