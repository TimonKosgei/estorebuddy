import logging
from urllib.parse import quote

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import instagram
from app.db import get_db
from app.models import Merchant, SocialAccount
from app.security import encrypt, make_state, state_is_valid

log = logging.getLogger("estorebuddy.auth")
router = APIRouter(prefix="/auth/instagram", tags=["auth"])


def _dashboard(query: str = "") -> RedirectResponse:
    # Same origin as the API, so a relative redirect is enough.
    return RedirectResponse(f"/?{query}" if query else "/")


@router.get("/login")
def login():
    """The dashboard's 'Connect Instagram' button points here."""
    return RedirectResponse(instagram.build_authorize_url(make_state()))


@router.get("/callback")
def callback(
    request: Request,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
    error_reason: str | None = None,
    db: Session = Depends(get_db),
):
    if error:  # e.g. user pressed "Cancel"
        return _dashboard(f"ig_error={quote(error_reason or error)}")

    if not code or not state or not state_is_valid(state):
        raise HTTPException(400, "Invalid or expired login attempt. Please try again.")

    try:
        short_token, token_user_id, permissions = instagram.exchange_code(code)
        long_token, expires_at = instagram.to_long_lived(short_token)
        profile = instagram.get_profile(long_token)
    except httpx.HTTPStatusError as e:
        log.error("Instagram API error %s: %s", e.response.status_code, e.response.text)
        raise HTTPException(502, "Instagram rejected the request. Check the server logs.")
    except httpx.HTTPError as e:
        log.error("Network error talking to Instagram: %s", e)
        raise HTTPException(502, "Could not reach Instagram. Try again.")

    ig_id = str(profile.get("user_id") or token_user_id)
    username = profile.get("username", ig_id)

    account = db.scalar(
        select(SocialAccount).where(
            SocialAccount.channel == "instagram", SocialAccount.external_id == ig_id
        )
    )
    if account:  # reconnecting: just refresh the token
        merchant_id = account.merchant_id
        account.access_token_enc = encrypt(long_token)
        account.token_expires_at = expires_at
        account.username = username
        account.scopes = permissions
    else:  # first login: create the merchant and link the account
        merchant = Merchant(business_name=username)
        db.add(merchant)
        db.flush()
        merchant_id = merchant.merchant_id
        db.add(
            SocialAccount(
                merchant_id=merchant.merchant_id,
                channel="instagram",
                external_id=ig_id,
                username=username,
                access_token_enc=encrypt(long_token),
                token_expires_at=expires_at,
                scopes=permissions,
            )
        )
    db.commit()

    request.session["merchant_id"] = str(merchant_id)  # log the merchant in
    return _dashboard()


# --- Placeholders required by the Meta dashboard; real logic comes later ---
@router.post("/deauthorize")
def deauthorize():
    return {"ok": True}


@router.post("/delete")
def delete_request():
    return {"ok": True}
