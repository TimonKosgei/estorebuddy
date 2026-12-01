import logging
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.db import get_db
from app.deps import get_current_merchant
from app.models import Merchant, Product, PublishedMedia
from app.services.publishing import PublishError, publish_post
from app.storage import UPLOAD_DIR

log = logging.getLogger("estorebuddy.posts")
router = APIRouter(prefix="/api/posts", tags=["posts"])

MAX_BYTES = 8 * 1024 * 1024
MAX_CAPTION = 2200


def _out(p: PublishedMedia) -> dict:
    product = p.product
    product_context = None
    if product:
        product_context = {
            "id": str(product.product_id),
            "name": product.name,
            "description": product.description,
            "category": product.category,
            "kind": product.kind,
            "variants": [
                {
                    "id": str(variant.variant_id),
                    "sku": variant.sku,
                    "size": variant.size,
                    "color": variant.color,
                    "price": float(variant.price),
                    "stock_qty": variant.stock_qty,
                }
                for variant in product.variants
            ],
        }
    return {
        "id": str(p.media_id),
        "caption": p.caption,
        "image_path": f"/media/{p.image_filename}",
        "status": p.status,
        "error": p.error,
        "permalink": p.permalink,
        "product_id": str(p.product_id) if p.product_id else None,
        "product_name": product.name if product else None,
        "product_context": product_context,
        "created_at": p.created_at,
        "scheduled_for": p.scheduled_for,
        "attempts": p.attempts,
        "published_at": p.published_at,
    }


def _parse_range_datetime(value: str, name: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        raise HTTPException(400, f"{name} must be an ISO 8601 datetime with a timezone offset.")
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise HTTPException(400, f"{name} must include a timezone offset.")
    return parsed.astimezone(timezone.utc)


@router.get("")
def list_posts(
    start: str | None = Query(None),
    end: str | None = Query(None),
    merchant: Merchant = Depends(get_current_merchant),
    db: Session = Depends(get_db),
):
    query = (
        select(PublishedMedia)
        .where(PublishedMedia.merchant_id == merchant.merchant_id)
        .options(selectinload(PublishedMedia.product).selectinload(Product.variants))
    )
    if start is not None and end is not None:
        start_at = _parse_range_datetime(start, "start")
        end_at = _parse_range_datetime(end, "end")
        if end_at <= start_at:
            raise HTTPException(400, "The end date must be after the start date.")
        if end_at - start_at > timedelta(days=62):
            raise HTTPException(400, "The date range cannot be longer than 62 days.")

        effective_time = func.coalesce(
            PublishedMedia.scheduled_for,
            PublishedMedia.published_at,
            PublishedMedia.created_at,
        )
        query = (
            query.where(effective_time >= start_at, effective_time < end_at)
            .order_by(effective_time.asc())
            .limit(200)
        )
    else:
        query = query.order_by(PublishedMedia.created_at.desc()).limit(20)

    rows = db.scalars(query).all()
    return [_out(p) for p in rows]


@router.post("")
def create_post(
    image: UploadFile = File(...),
    caption: str = Form(""),
    product_id: str | None = Form(None),
    scheduled_for: str | None = Form(None),
    merchant: Merchant = Depends(get_current_merchant),
    db: Session = Depends(get_db),
):
    """Optionally link and schedule a post, or publish it immediately."""
    caption = caption.strip()
    if len(caption) > MAX_CAPTION:
        raise HTTPException(400, f"Caption is too long. The limit is {MAX_CAPTION} characters.")

    account = next((a for a in merchant.accounts if a.channel == "instagram"), None)
    if account is None:
        raise HTTPException(400, "Connect your Instagram account first.")
    if account.token_expires_at < datetime.now(timezone.utc):
        raise HTTPException(400, "Your Instagram connection has expired. Log out and connect again.")

    product = None
    if product_id:
        try:
            pid = uuid.UUID(product_id)
        except ValueError:
            raise HTTPException(400, "That product wasn't found.")
        product = db.scalar(
            select(Product)
            .where(
                Product.product_id == pid,
                Product.merchant_id == merchant.merchant_id,
                Product.is_active.is_(True),
            )
            .options(selectinload(Product.variants))
        )
        if product is None:
            raise HTTPException(400, "That product wasn't found.")

    scheduled_at = None
    if scheduled_for is not None:
        try:
            parsed_schedule = datetime.fromisoformat(scheduled_for)
        except ValueError:
            raise HTTPException(
                400, "Enter a valid scheduled date and time with a timezone offset."
            )
        if parsed_schedule.tzinfo is None or parsed_schedule.utcoffset() is None:
            raise HTTPException(
                400, "Enter a valid scheduled date and time with a timezone offset."
            )

        now = datetime.now(timezone.utc)
        scheduled_at = parsed_schedule.astimezone(timezone.utc)
        if scheduled_at < now + timedelta(minutes=2):
            raise HTTPException(400, "Schedule the post at least 2 minutes from now.")
        if scheduled_at > now + timedelta(days=30):
            raise HTTPException(400, "Posts can only be scheduled up to 30 days ahead.")
        if scheduled_at >= account.token_expires_at:
            raise HTTPException(
                400, "Schedule the post before your Instagram connection expires."
            )

    data = image.file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "That image is larger than 8 MB. Choose a smaller one.")
    if data[:3] != b"\xff\xd8\xff":  # JPEG files start with these bytes
        raise HTTPException(400, "Choose a JPEG image (.jpg or .jpeg).")

    filename = f"{uuid.uuid4().hex}.jpg"  # random name: the file is public by URL
    (UPLOAD_DIR / filename).write_bytes(data)

    post = PublishedMedia(
        merchant_id=merchant.merchant_id,
        account_id=account.account_id,
        product_id=product.product_id if product else None,
        caption=caption,
        image_filename=filename,
        status="SCHEDULED" if scheduled_at else "FAILED",
        scheduled_for=scheduled_at,
    )
    if scheduled_at:
        db.add(post)
        db.commit()
        db.refresh(post)
        return _out(post)

    try:
        publish_post(db, post, account)
    except PublishError as e:
        post.error = str(e)
        db.add(post)
        db.commit()
        raise HTTPException(502, str(e))

    db.add(post)
    db.commit()
    db.refresh(post)
    return _out(post)


@router.post("/{post_id}/cancel")
def cancel_post(
    post_id: str,
    merchant: Merchant = Depends(get_current_merchant),
    db: Session = Depends(get_db),
):
    try:
        parsed_id = uuid.UUID(post_id)
    except ValueError:
        raise HTTPException(404, "Post not found.")

    post = db.scalar(
        select(PublishedMedia)
        .where(
            PublishedMedia.media_id == parsed_id,
            PublishedMedia.merchant_id == merchant.merchant_id,
        )
        .with_for_update()
    )
    if post is None:
        raise HTTPException(404, "Post not found.")
    if post.status != "SCHEDULED":
        raise HTTPException(409, "Only scheduled posts can be cancelled.")

    post.status = "CANCELLED"
    db.commit()
    db.refresh(post)
    return _out(post)
