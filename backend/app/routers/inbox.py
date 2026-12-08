from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import instagram
from app.db import SessionLocal, get_db
from app.deps import get_current_merchant
from app.models import (
    InstagramConversation,
    InstagramMessage,
    Merchant,
    Product,
    PublishedMedia,
    SocialAccount,
    WebhookEvent,
)
from app.security import decrypt
from app.services.inbox_updates import notify_inbox_update, stream_inbox_updates

router = APIRouter(prefix="/api/inbox", tags=["inbox"])
STANDARD_REPLY_WINDOW = timedelta(hours=24)


class SendMessageRequest(BaseModel):
    text: str

    @field_validator("text")
    @classmethod
    def validate_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Message cannot be blank.")
        if len(value.encode("utf-8")) > 1000:
            raise ValueError("Instagram messages must be 1000 UTF-8 bytes or fewer.")
        return value


def _text(value: object) -> str:
    return value if isinstance(value, str) else ""


def _message_dict(message: InstagramMessage) -> dict:
    return {
        "id": str(message.message_id),
        "direction": message.direction,
        "text": message.text,
        "attachment_type": message.attachment_type,
        "sent_at": message.sent_at,
    }


@router.get("/events")
def inbox_events(request: Request):
    raw_merchant_id = request.session.get("merchant_id")
    try:
        merchant_id = UUID(raw_merchant_id)
    except (ValueError, TypeError):
        request.session.clear()
        raise HTTPException(401, "Not logged in")

    db = SessionLocal()
    try:
        if db.get(Merchant, merchant_id) is None:
            request.session.clear()
            raise HTTPException(401, "Not logged in")
    finally:
        db.close()

    return StreamingResponse(
        stream_inbox_updates(request, merchant_id),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/comments")
def list_comment_activity(
    limit: int = Query(50, ge=1, le=100),
    merchant: Merchant = Depends(get_current_merchant),
    db: Session = Depends(get_db),
) -> list[dict]:
    """Return recent comments and reply outcomes for this merchant's Instagram accounts."""
    rows = db.execute(
        select(WebhookEvent, PublishedMedia, Product)
        .join(
            SocialAccount,
            (SocialAccount.external_id == WebhookEvent.ig_account_id)
            & (SocialAccount.channel == "instagram"),
        )
        .outerjoin(
            PublishedMedia,
            PublishedMedia.media_id == WebhookEvent.published_media_id,
        )
        .outerjoin(Product, Product.product_id == PublishedMedia.product_id)
        .where(
            SocialAccount.merchant_id == merchant.merchant_id,
            WebhookEvent.field == "comments",
        )
        .order_by(WebhookEvent.received_at.desc())
        .limit(limit)
    ).all()

    comments = []
    for event, post, product in rows:
        payload = event.raw_payload
        value = payload.get("value") if isinstance(payload, dict) else None
        value = value if isinstance(value, dict) else {}
        author = value.get("from")
        author = author if isinstance(author, dict) else {}

        comments.append(
            {
                "id": str(event.event_id),
                "customer_username": _text(author.get("username")) or "Instagram user",
                "text": _text(value.get("text")),
                "received_at": event.received_at,
                "status": event.status,
                "error": event.error,
                "reply_text": event.reply_text,
                "processed_at": event.processed_at,
                "product_name": product.name if product else None,
                "post_caption": post.caption if post else None,
                "post_image_path": f"/media/{post.image_filename}" if post else None,
                "post_permalink": post.permalink if post else None,
            }
        )

    return comments


@router.get("/conversations")
def list_conversations(
    limit: int = Query(50, ge=1, le=100),
    merchant: Merchant = Depends(get_current_merchant),
    db: Session = Depends(get_db),
) -> list[dict]:
    now = datetime.now(timezone.utc)
    conversations = db.scalars(
        select(InstagramConversation)
        .where(InstagramConversation.merchant_id == merchant.merchant_id)
        .order_by(InstagramConversation.last_message_at.desc())
        .limit(limit)
    ).all()
    return [
        {
            "id": str(conversation.conversation_id),
            "customer_label": f"Instagram user · {conversation.customer_id[-6:]}",
            "last_message_preview": conversation.last_message_preview,
            "last_message_at": conversation.last_message_at,
            "last_inbound_at": conversation.last_inbound_at,
            "reply_window_expires_at": (
                conversation.last_inbound_at + STANDARD_REPLY_WINDOW
                if conversation.last_inbound_at
                else None
            ),
            "can_reply": bool(
                conversation.last_inbound_at
                and now < conversation.last_inbound_at + STANDARD_REPLY_WINDOW
            ),
        }
        for conversation in conversations
    ]


@router.get("/conversations/{conversation_id}/messages")
def list_conversation_messages(
    conversation_id: UUID,
    limit: int = Query(100, ge=1, le=200),
    merchant: Merchant = Depends(get_current_merchant),
    db: Session = Depends(get_db),
) -> list[dict]:
    conversation = db.scalar(
        select(InstagramConversation).where(
            InstagramConversation.conversation_id == conversation_id,
            InstagramConversation.merchant_id == merchant.merchant_id,
        )
    )
    if conversation is None:
        raise HTTPException(404, "Conversation not found.")

    messages = db.scalars(
        select(InstagramMessage)
        .where(InstagramMessage.conversation_id == conversation.conversation_id)
        .order_by(InstagramMessage.sent_at.desc())
        .limit(limit)
    ).all()
    return [_message_dict(message) for message in reversed(messages)]


@router.post("/conversations/{conversation_id}/messages", status_code=201)
def send_conversation_message(
    conversation_id: UUID,
    body: SendMessageRequest,
    merchant: Merchant = Depends(get_current_merchant),
    db: Session = Depends(get_db),
) -> dict:
    result = db.execute(
        select(InstagramConversation, SocialAccount)
        .join(SocialAccount, SocialAccount.account_id == InstagramConversation.account_id)
        .where(
            InstagramConversation.conversation_id == conversation_id,
            InstagramConversation.merchant_id == merchant.merchant_id,
            SocialAccount.merchant_id == merchant.merchant_id,
        )
    ).first()
    if result is None:
        raise HTTPException(404, "Conversation not found.")
    conversation, account = result

    now = datetime.now(timezone.utc)
    if (
        conversation.last_inbound_at is None
        or now >= conversation.last_inbound_at + STANDARD_REPLY_WINDOW
    ):
        raise HTTPException(
            409,
            "The 24-hour Instagram reply window has expired. Wait for the customer to message again.",
        )
    if account.token_expires_at <= now:
        raise HTTPException(409, "Your Instagram connection expired. Reconnect Instagram.")

    try:
        platform_message_id = instagram.send_direct_message(
            account.external_id,
            conversation.customer_id,
            decrypt(account.access_token_enc),
            body.text,
        )
    except instagram.InstagramError as error:
        raise HTTPException(502, str(error)) from error

    message = InstagramMessage(
        conversation_id=conversation.conversation_id,
        platform_message_id=platform_message_id,
        direction="OUTBOUND",
        text=body.text,
        sent_at=now,
    )
    db.add(message)
    conversation.last_message_preview = body.text[:200]
    conversation.last_message_at = now
    notify_inbox_update(db, merchant.merchant_id)
    db.commit()
    db.refresh(message)
    return _message_dict(message)
