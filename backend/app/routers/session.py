from fastapi import APIRouter, Depends, Request

from app.deps import get_current_merchant
from app.models import Merchant

router = APIRouter(prefix="/api", tags=["session"])


@router.get("/me")
def me(merchant: Merchant = Depends(get_current_merchant)):
    """The logged-in merchant and their connected accounts. Never returns tokens."""
    return {
        "merchant_id": str(merchant.merchant_id),
        "business_name": merchant.business_name,
        "accounts": [
            {
                "channel": a.channel,
                "username": a.username,
                "token_expires_at": a.token_expires_at,
            }
            for a in merchant.accounts
        ],
    }


@router.post("/logout")
def logout(request: Request):
    request.session.clear()
    return {"ok": True}
