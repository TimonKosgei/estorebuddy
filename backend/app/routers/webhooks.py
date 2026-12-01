import hashlib
import hmac
import json
import logging

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from fastapi.responses import PlainTextResponse
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_db
from app.models import WebhookEvent

log = logging.getLogger("estorebuddy.webhooks")
router = APIRouter(prefix="/webhooks", tags=["webhooks"])


def _dedup_key(field: str | None, item: dict) -> str:
    if field == "comments":
        value = item.get("value")
        event_id = value.get("id") if isinstance(value, dict) else None
        prefix = "comment"
    elif field == "messages":
        message = item.get("message")
        event_id = message.get("mid") if isinstance(message, dict) else None
        prefix = "message"
    else:
        event_id = None
        prefix = ""

    if event_id is not None:
        key = f"{prefix}:{event_id}"
        if len(key) <= 200:
            return key

    canonical = json.dumps(item, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return "hash:" + hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _matching_secret(signature: str | None, raw_body: bytes) -> str | None:
    if not signature:
        return None
    algorithm, separator, supplied_digest = signature.partition("=")
    if not separator or algorithm != "sha256":
        return None

    for name, secret in (
        ("meta_app_secret", settings.meta_app_secret),
        ("instagram_app_secret", settings.instagram_app_secret),
    ):
        if not secret:
            continue
        expected = hmac.new(secret.encode(), raw_body, hashlib.sha256).hexdigest()
        try:
            supplied = supplied_digest.encode("ascii")
        except UnicodeEncodeError:
            return None
        if hmac.compare_digest(expected.encode("ascii"), supplied):
            return name
    return None


@router.get("/instagram", response_class=PlainTextResponse)
def verify_instagram_webhook(
    mode: str = Query(alias="hub.mode"),
    challenge: str = Query(alias="hub.challenge"),
    verify_token: str = Query(alias="hub.verify_token"),
):
    expected = settings.webhook_verify_token
    if (
        mode != "subscribe"
        or not expected
        or not hmac.compare_digest(verify_token.encode("utf-8"), expected.encode("utf-8"))
    ):
        raise HTTPException(403, "Webhook verification failed.")
    return PlainTextResponse(challenge)


@router.post("/instagram")
async def receive_instagram_webhook(
    request: Request,
    db: Session = Depends(get_db),
    signature: str | None = Header(None, alias="X-Hub-Signature-256"),
):
    raw_body = await request.body()
    matched_setting = _matching_secret(signature, raw_body)
    if matched_setting is None:
        log.warning("Webhook signature mismatch (body %d bytes)", len(raw_body))
        raise HTTPException(403, "Invalid webhook signature.")
    log.info("Webhook signature verified (matched=%s)", matched_setting)

    try:
        body = json.loads(raw_body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise HTTPException(400, "Webhook body must contain valid JSON.")
    if not isinstance(body, dict):
        raise HTTPException(400, "Webhook body must be a JSON object.")

    object_type = body.get("object")
    object_type = object_type if isinstance(object_type, str) else None
    events = []
    entries = body.get("entry", [])
    if isinstance(entries, list):
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            account_id = entry.get("id")
            account_id = str(account_id) if account_id is not None else None
            changes = entry.get("changes", [])
            if isinstance(changes, list):
                for item in changes:
                    if not isinstance(item, dict):
                        continue
                    field = item.get("field")
                    field = field if isinstance(field, str) else None
                    events.append((field, account_id, item))
            messages = entry.get("messaging", [])
            if isinstance(messages, list):
                for item in messages:
                    if isinstance(item, dict):
                        events.append(("messages", account_id, item))

    outcomes = []
    for field, account_id, item in events:
        statement = (
            insert(WebhookEvent)
            .values(
                dedup_key=_dedup_key(field, item),
                object_type=object_type,
                field=field,
                ig_account_id=account_id,
                raw_payload=item,
                status="RECEIVED",
            )
            .on_conflict_do_nothing(index_elements=["dedup_key"])
        )
        result = db.execute(statement)
        outcomes.append((field or "unknown", "new" if result.rowcount == 1 else "duplicate"))

    if outcomes:
        db.commit()
        for field, outcome in outcomes:
            log.info("Webhook item field=%s outcome=%s", field, outcome)
    return {"ok": True}
