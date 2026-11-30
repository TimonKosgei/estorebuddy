import uuid
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.db import get_db
from app.deps import get_current_merchant
from app.models import Merchant, Product, ProductVariant, utcnow

router = APIRouter(prefix="/api", tags=["inventory"])

LOW_STOCK_AT = 5  # this many or fewer counts as "low stock"


def _clean(value):
    if value is None:
        return None
    value = str(value).strip()
    return value or None


class VariantIn(BaseModel):
    size: str | None = Field(None, max_length=30)
    color: str | None = Field(None, max_length=30)
    price: Decimal = Field(ge=0, max_digits=10, decimal_places=2)
    stock_qty: int = Field(0, ge=0, le=100000)

    @field_validator("size", "color", mode="before")
    @classmethod
    def _strip(cls, v):
        return _clean(v)


class ProductIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=255)
    description: str = ""
    category: str | None = Field(None, max_length=100)
    kind: Literal["standard", "one_off"] = "standard"
    variants: list[VariantIn] = Field(min_length=1, max_length=50)


class ProductPatch(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str | None = Field(None, min_length=1, max_length=255)
    description: str | None = None
    category: str | None = Field(None, max_length=100)
    is_active: bool | None = None


class VariantPatch(BaseModel):
    price: Decimal | None = Field(None, ge=0, max_digits=10, decimal_places=2)
    stock_qty: int | None = Field(None, ge=0, le=100000)


# ---------------------------------------------------------------- helpers

def _status(kind: str, qty: int) -> str:
    if qty == 0:
        return "sold" if kind == "one_off" else "out"
    if kind == "one_off":
        return "in"
    return "low" if qty <= LOW_STOCK_AT else "in"


def _variant_out(v: ProductVariant, kind: str) -> dict:
    return {
        "id": str(v.variant_id),
        "sku": v.sku,
        "size": v.size,
        "color": v.color,
        "price": float(v.price),
        "stock_qty": v.stock_qty,
        "status": _status(kind, v.stock_qty),
        "stock_updated_at": v.stock_updated_at,
    }


def _product_out(p: Product) -> dict:
    total = sum(v.stock_qty for v in p.variants)
    return {
        "id": str(p.product_id),
        "name": p.name,
        "description": p.description,
        "category": p.category,
        "kind": p.kind,
        "total_stock": total,
        "status": _status(p.kind, total),
        "variants": [_variant_out(v, p.kind) for v in p.variants],
    }


def _uuid(raw: str) -> uuid.UUID:
    try:
        return uuid.UUID(raw)
    except ValueError:
        raise HTTPException(404, "Not found")


def _own_product(db: Session, merchant: Merchant, product_id: str) -> Product:
    product = db.scalar(
        select(Product).where(
            Product.product_id == _uuid(product_id), Product.merchant_id == merchant.merchant_id
        )
    )
    if product is None:
        raise HTTPException(404, "Product not found")
    return product


def _combo(size, color) -> tuple:
    return ((size or "").lower(), (color or "").lower())


# ----------------------------------------------------------------- routes

@router.get("/products")
def list_products(merchant: Merchant = Depends(get_current_merchant), db: Session = Depends(get_db)):
    rows = db.scalars(
        select(Product)
        .where(Product.merchant_id == merchant.merchant_id, Product.is_active.is_(True))
        .options(selectinload(Product.variants))
        .order_by(Product.created_at.desc())
    ).all()
    return [_product_out(p) for p in rows]


@router.post("/products", status_code=201)
def create_product(
    body: ProductIn,
    merchant: Merchant = Depends(get_current_merchant),
    db: Session = Depends(get_db),
):
    one_off = body.kind == "one_off"
    if one_off and len(body.variants) != 1:
        raise HTTPException(400, "A one-of-a-kind piece has exactly one version.")
    combos = [_combo(v.size, v.color) for v in body.variants]
    if len(set(combos)) != len(combos):
        raise HTTPException(400, "Two rows have the same size and color.")

    product = Product(
        merchant_id=merchant.merchant_id,
        name=body.name,
        description=body.description,
        category=_clean(body.category),
        kind=body.kind,
    )
    for v in body.variants:
        product.variants.append(
            ProductVariant(
                size=v.size,
                color=v.color,
                price=v.price,
                stock_qty=1 if one_off else v.stock_qty,
                stock_updated_at=utcnow(),
            )
        )
    db.add(product)
    db.commit()
    db.refresh(product)
    return _product_out(product)


@router.patch("/products/{product_id}")
def update_product(
    product_id: str,
    body: ProductPatch,
    merchant: Merchant = Depends(get_current_merchant),
    db: Session = Depends(get_db),
):
    product = _own_product(db, merchant, product_id)
    for key, value in body.model_dump(exclude_unset=True).items():
        if key == "name" and value is None:
            continue
        if key == "category":
            value = _clean(value)
        if key == "description" and value is None:
            value = ""
        setattr(product, key, value)
    db.commit()
    db.refresh(product)
    return _product_out(product)


@router.post("/products/{product_id}/variants", status_code=201)
def add_variant(
    product_id: str,
    body: VariantIn,
    merchant: Merchant = Depends(get_current_merchant),
    db: Session = Depends(get_db),
):
    product = _own_product(db, merchant, product_id)
    if product.kind == "one_off":
        raise HTTPException(400, "A one-of-a-kind piece can't have extra sizes or colors.")
    if _combo(body.size, body.color) in {_combo(v.size, v.color) for v in product.variants}:
        raise HTTPException(400, "This product already has that size and color.")
    product.variants.append(
        ProductVariant(
            size=body.size,
            color=body.color,
            price=body.price,
            stock_qty=body.stock_qty,
            stock_updated_at=utcnow(),
        )
    )
    db.commit()
    db.refresh(product)
    return _product_out(product)


@router.patch("/variants/{variant_id}")
def update_variant(
    variant_id: str,
    body: VariantPatch,
    merchant: Merchant = Depends(get_current_merchant),
    db: Session = Depends(get_db),
):
    variant = db.scalar(
        select(ProductVariant)
        .join(Product)
        .where(
            ProductVariant.variant_id == _uuid(variant_id),
            Product.merchant_id == merchant.merchant_id,
        )
    )
    if variant is None:
        raise HTTPException(404, "Variant not found")

    kind = variant.product.kind
    if body.price is not None:
        variant.price = body.price
    if body.stock_qty is not None:
        if kind == "one_off" and body.stock_qty > 1:
            raise HTTPException(400, "A one-of-a-kind piece can only have 0 or 1 in stock.")
        variant.stock_qty = body.stock_qty
        variant.stock_updated_at = utcnow()  # saving stock, even unchanged, confirms it
    db.commit()
    db.refresh(variant)
    return _variant_out(variant, kind)
