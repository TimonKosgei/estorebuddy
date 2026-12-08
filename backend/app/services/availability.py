"""Load current product availability for a mapped Instagram comment."""
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models import Product, PublishedMedia, WebhookEvent


def _variant_status(kind: str, stock_qty: int) -> str:
    if stock_qty == 0:
        return "sold" if kind == "one_off" else "out"
    if kind == "one_off":
        return "in"
    return "low" if stock_qty <= 5 else "in"


def get_event_availability_context(db: Session, event: WebhookEvent) -> dict | None:
    """Return fresh product and variant data for an event's linked post, if any."""
    if event.published_media_id is None or event.merchant_id is None:
        return None

    post = db.scalar(
        select(PublishedMedia)
        .where(
            PublishedMedia.media_id == event.published_media_id,
            PublishedMedia.merchant_id == event.merchant_id,
        )
        .options(selectinload(PublishedMedia.product).selectinload(Product.variants))
    )
    if post is None:
        return None

    product = post.product
    if product is None or product.merchant_id != event.merchant_id:
        return None

    variants = [
        {
            "sku": variant.sku,
            "size": variant.size,
            "color": variant.color,
            "price": f"{variant.price:.2f}",
            "stock_qty": variant.stock_qty,
            "availability": _variant_status(product.kind, variant.stock_qty),
            "stock_updated_at": variant.stock_updated_at.isoformat(),
        }
        for variant in product.variants
    ]
    total_stock = sum(variant.stock_qty for variant in product.variants)
    availability = (
        "inactive"
        if not product.is_active
        else _variant_status(product.kind, total_stock)
    )

    return {
        "post_id": str(post.media_id),
        "product": {
            "id": str(product.product_id),
            "name": product.name,
            "description": product.description,
            "category": product.category,
            "kind": product.kind,
            "is_active": product.is_active,
            "total_stock": total_stock,
            "availability": availability,
            "variants": variants,
        },
    }
