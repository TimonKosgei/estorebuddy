import hashlib
import hmac
import json
import logging
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from fastapi.responses import PlainTextResponse
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_db
from app.models import (
    InstagramConversation,
    InstagramMessage,
    PublishedMedia,
    SocialAccount,
    WebhookEvent,
)
from app.services.inbox_updates import notify_inbox_update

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


def _map_comment_to_post(
    db: Session,
    event: WebhookEvent,
    field: str | None,
    item: dict,
) -> None:
    """Map a comment webhook item to the merchant and published post it belongs to."""
    if field != "comments":
        return

    value = item.get("value")
    media = value.get("media") if isinstance(value, dict) else None
    media_id = media.get("id") if isinstance(media, dict) else None
    if not media_id or not event.ig_account_id:
        return

    account = db.scalar(
        select(SocialAccount).where(
            SocialAccount.channel == "instagram",
            SocialAccount.external_id == event.ig_account_id,
        )
    )
    if account is None:
        return

    event.merchant_id = account.merchant_id
    post = db.scalar(
        select(PublishedMedia).where(
            PublishedMedia.account_id == account.account_id,
            PublishedMedia.platform_media_id == str(media_id),
        )
    )
    if post is None:
        return

    event.published_media_id = post.media_id


def _platform_time(value: object) -> datetime:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        try:
            timestamp = value / 1000 if value > 100_000_000_000 else value
            return datetime.fromtimestamp(timestamp, timezone.utc)
        except (OverflowError, OSError, ValueError):
            pass
    return datetime.now(timezone.utc)


def _identity(value: object) -> str | None:
    if isinstance(value, (str, int)) and not isinstance(value, bool):
        return str(value)
    return None


def _store_direct_message(
    db: Session, event: WebhookEvent, account_id: str | None, item: dict
) -> uuid.UUID | None:
    message = item.get("message")
    if not isinstance(message, dict):
        event.status = "IGNORED"
        event.processed_at = datetime.now(timezone.utc)
        return None

    account = db.scalar(
        select(SocialAccount).where(
            SocialAccount.channel == "instagram",
            SocialAccount.external_id == account_id,
        )
    )
    if account is None:
        event.status = "IGNORED"
        event.processed_at = datetime.now(timezone.utc)
        return None

    sender = item.get("sender")
    recipient = item.get("recipient")
    sender_id = _identity(sender.get("id")) if isinstance(sender, dict) else None
    recipient_id = _identity(recipient.get("id")) if isinstance(recipient, dict) else None
    is_outbound = bool(message.get("is_echo")) or sender_id == account.external_id
    customer_id = recipient_id if is_outbound else sender_id
    if customer_id is None or customer_id == account.external_id:
        event.status = "IGNORED"
        event.processed_at = datetime.now(timezone.utc)
        return None

    sent_at = _platform_time(item.get("timestamp"))
    text_value = message.get("text")
    text_value = text_value if isinstance(text_value, str) else None
    attachments = message.get("attachments")
    attachment_type = None
    if isinstance(attachments, list) and attachments and isinstance(attachments[0], dict):
        kind = attachments[0].get("type")
        attachment_type = kind if isinstance(kind, str) else None

    preview = text_value
    if not preview:
        preview = {
            "image": "Photo",
            "video": "Video",
            "audio": "Audio",
            "file": "File",
        }.get(attachment_type, "Shared content")

    platform_message_id = _identity(message.get("mid"))
    if platform_message_id:
        existing_message = db.scalar(
            select(InstagramMessage).where(
                InstagramMessage.platform_message_id == platform_message_id
            )
        )
        if existing_message is not None:
            event.merchant_id = account.merchant_id
            event.status = "PROCESSED"
            event.error = None
            event.processed_at = datetime.now(timezone.utc)
            return account.merchant_id

    db.execute(
        insert(InstagramConversation)
        .values(
            conversation_id=uuid.uuid4(),
            merchant_id=account.merchant_id,
            account_id=account.account_id,
            customer_id=customer_id,
            last_message_preview=preview[:200],
            last_message_at=sent_at,
            last_inbound_at=None if is_outbound else sent_at,
            created_at=datetime.now(timezone.utc),
        )
        .on_conflict_do_nothing(constraint="uq_instagram_conversations_account_customer")
    )
    conversation = db.scalar(
        select(InstagramConversation)
        .where(
            InstagramConversation.account_id == account.account_id,
            InstagramConversation.customer_id == customer_id,
        )
        .with_for_update()
    )
    if conversation is None:
        raise RuntimeError("Could not create the Instagram conversation.")

    if sent_at >= conversation.last_message_at:
        conversation.last_message_at = sent_at
        conversation.last_message_preview = preview[:200]
    if not is_outbound and (
        conversation.last_inbound_at is None or sent_at > conversation.last_inbound_at
    ):
        conversation.last_inbound_at = sent_at

    message_values = {
        "message_id": uuid.uuid4(),
        "conversation_id": conversation.conversation_id,
        "platform_message_id": platform_message_id,
        "direction": "OUTBOUND" if is_outbound else "INBOUND",
        "text": text_value,
        "attachment_type": attachment_type,
        "sent_at": sent_at,
    }
    if platform_message_id:
        db.execute(
            insert(InstagramMessage)
            .values(**message_values)
            .on_conflict_do_nothing(index_elements=["platform_message_id"])
        )
    else:
        db.add(InstagramMessage(**message_values))

    event.merchant_id = account.merchant_id
    event.status = "PROCESSED"
    event.error = None
    event.processed_at = datetime.now(timezone.utc)
    return account.merchant_id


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
    changed_merchants: set[uuid.UUID] = set()
    for field, account_id, item in events:
        dedup_key = _dedup_key(field, item)
        statement = (
            insert(WebhookEvent)
            .values(
                dedup_key=dedup_key,
                object_type=object_type,
                field=field,
                ig_account_id=account_id,
                raw_payload=item,
                status="RECEIVED",
            )
            .on_conflict_do_nothing(index_elements=["dedup_key"])
        )
        result = db.execute(statement)
        event = db.scalar(select(WebhookEvent).where(WebhookEvent.dedup_key == dedup_key))
        if event is not None:
            if field == "comments":
                _map_comment_to_post(db, event, field, item)
            elif field == "messages" and event.status != "PROCESSED":
                merchant_id = _store_direct_message(db, event, account_id, item)
                if merchant_id is not None:
                    changed_merchants.add(merchant_id)
            if event.merchant_id is not None and field == "comments":
                changed_merchants.add(event.merchant_id)
        outcomes.append((field or "unknown", "new" if result.rowcount == 1 else "duplicate"))

    if outcomes:
        for merchant_id in changed_merchants:
            notify_inbox_update(db, merchant_id)
        db.commit()
        for field, outcome in outcomes:
            log.info("Webhook item field=%s outcome=%s", field, outcome)
    return {"ok": True}
