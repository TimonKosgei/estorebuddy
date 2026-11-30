import uuid

from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Merchant


def get_current_merchant(request: Request, db: Session = Depends(get_db)) -> Merchant:
    raw = request.session.get("merchant_id")
    if not raw:
        raise HTTPException(401, "Not logged in")
    try:
        merchant = db.get(Merchant, uuid.UUID(raw))
    except ValueError:
        merchant = None
    if merchant is None:
        request.session.clear()
        raise HTTPException(401, "Not logged in")
    return merchant
