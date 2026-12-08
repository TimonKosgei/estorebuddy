"""PostgreSQL notifications used to push inbox changes to connected browsers."""
import asyncio
import logging
from collections.abc import AsyncIterator
from uuid import UUID

from fastapi import Request
from psycopg import AsyncConnection
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.config import settings

log = logging.getLogger("estorebuddy.inbox_updates")
CHANNEL = "estorebuddy_inbox"


def notify_inbox_update(db: Session, merchant_id: UUID) -> None:
    """Queue a notification that is delivered only when this transaction commits."""
    db.execute(
        text("SELECT pg_notify(:channel, :merchant_id)"),
        {"channel": CHANNEL, "merchant_id": str(merchant_id)},
    )


def _postgres_dsn() -> str:
    url = make_url(settings.database_url)
    if not url.drivername.startswith("postgresql"):
        raise RuntimeError("Inbox updates require PostgreSQL.")
    return url.set(drivername="postgresql").render_as_string(hide_password=False)


async def stream_inbox_updates(
    request: Request, merchant_id: UUID
) -> AsyncIterator[str]:
    """Listen for this merchant's notifications; EventSource reconnects on failure."""
    try:
        async with await AsyncConnection.connect(_postgres_dsn(), autocommit=True) as conn:
            await conn.execute(f"LISTEN {CHANNEL}")
            yield "retry: 5000\n: connected\n\n"
            while not await request.is_disconnected():
                received = False
                async for notification in conn.notifies(timeout=20, stop_after=1):
                    received = True
                    if notification.payload == str(merchant_id):
                        yield "event: inbox_update\ndata: {}\n\n"
                if not received:
                    yield ": keepalive\n\n"
    except asyncio.CancelledError:
        raise
    except Exception as error:
        log.error("Inbox event stream ended (%s).", type(error).__name__)
