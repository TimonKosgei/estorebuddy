import logging
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app import instagram
from app.config import settings
from app.db import get_db
from app.deps import get_current_merchant
from app.models import Merchant, Product, PublishedMedia
from app.security import decrypt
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
    }


@router.get("")
def list_posts(merchant: Merchant = Depends(get_current_merchant), db: Session = Depends(get_db)):
    rows = db.scalars(
        select(PublishedMedia)
        .where(PublishedMedia.merchant_id == merchant.merchant_id)
        .options(
            selectinload(PublishedMedia.product).selectinload(Product.variants)
        )
        .order_by(PublishedMedia.created_at.desc())
        .limit(20)
    ).all()
    return [_out(p) for p in rows]


@router.post("")
def create_post(
    image: UploadFile = File(...),
    caption: str = Form(""),
    product_id: str | None = Form(None),
    merchant: Merchant = Depends(get_current_merchant),
    db: Session = Depends(get_db),
):
    """Optionally link the post to a product, save the photo, then publish it."""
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

    data = image.file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "That image is larger than 8 MB. Choose a smaller one.")
    if data[:3] != b"\xff\xd8\xff":  # JPEG files start with these bytes
        raise HTTPException(400, "Choose a JPEG image (.jpg or .jpeg).")

    filename = f"{uuid.uuid4().hex}.jpg"  # random name: the file is public by URL
    (UPLOAD_DIR / filename).write_bytes(data)
    image_url = f"{settings.public_base_url.rstrip('/')}/media/{filename}"

    post = PublishedMedia(
        merchant_id=merchant.merchant_id,
        account_id=account.account_id,
        product_id=product.product_id if product else None,
        caption=caption,
        image_filename=filename,
        status="FAILED",
    )
    token = decrypt(account.access_token_enc)

    try:
        container_id = instagram.create_image_container(account.external_id, token, image_url, caption)
        instagram.wait_until_ready(container_id, token)
        post.platform_media_id = instagram.publish_container(account.external_id, token, container_id)
        post.status = "PUBLISHED"
        post.permalink = instagram.get_permalink(post.platform_media_id, token)
    except instagram.InstagramError as e:
        post.error = str(e)
        db.add(post)
        db.commit()
        raise HTTPException(502, str(e))

    db.add(post)
    db.commit()
    db.refresh(post)
    return _out(post)
