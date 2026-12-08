"""Thin client for Instagram API with Instagram Login (Business Login + Content Publishing)."""
import json
import logging
import time
from datetime import datetime, timedelta, timezone
from urllib.parse import quote, urlencode

import httpx

from app.config import settings

log = logging.getLogger("estorebuddy.instagram")

# httpx logs every request URL at INFO level, and several Instagram calls put the
# access token in the URL query string. Keep httpx quiet so tokens never reach logs.
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)

AUTH_URL = "https://www.instagram.com/oauth/authorize"
TOKEN_URL = "https://api.instagram.com/oauth/access_token"
GRAPH_URL = "https://graph.instagram.com"

# Merchants must reconnect once to grant the comments and messages permissions.
SCOPES = [
    "instagram_business_basic",
    "instagram_business_content_publish",
    "instagram_business_manage_comments",
    "instagram_business_manage_messages",
]


def _safe_response_body(response: httpx.Response, token: str) -> str:
    """Keep response diagnostics useful without logging access tokens."""
    encoded_token = quote(token, safe="")

    def redact(value):
        if isinstance(value, dict):
            return {
                key: "[REDACTED]" if "token" in key.lower() else redact(item)
                for key, item in value.items()
            }
        if isinstance(value, list):
            return [redact(item) for item in value]
        if isinstance(value, str):
            return value.replace(encoded_token, "[REDACTED]").replace(
                token, "[REDACTED]"
            )
        return value

    try:
        return json.dumps(redact(response.json()), ensure_ascii=True)
    except ValueError:
        return response.text.replace(encoded_token, "[REDACTED]").replace(
            token, "[REDACTED]"
        )


class InstagramError(Exception):
    """A problem talking to Instagram, with a message that is safe to show the merchant."""


def redirect_uri() -> str:
    return f"{settings.public_base_url.rstrip('/')}/auth/instagram/callback"


def build_authorize_url(state: str) -> str:
    params = {
        "client_id": settings.instagram_app_id,
        "redirect_uri": redirect_uri(),
        "response_type": "code",
        "scope": ",".join(SCOPES),
        "state": state,
    }
    return f"{AUTH_URL}?{urlencode(params, safe=',')}"


# ---------------------------------------------------------------- login

def exchange_code(code: str) -> tuple[str, str, str]:
    """Authorization code -> (short_lived_token, ig_user_id, permissions)."""
    r = httpx.post(
        TOKEN_URL,
        data={
            "client_id": settings.instagram_app_id,
            "client_secret": settings.instagram_app_secret,
            "grant_type": "authorization_code",
            "redirect_uri": redirect_uri(),
            "code": code,
        },
        timeout=15,
    )
    r.raise_for_status()
    body = r.json()
    if "data" in body:
        body = body["data"][0]
    return body["access_token"], str(body["user_id"]), body.get("permissions", "")


def to_long_lived(short_token: str) -> tuple[str, datetime]:
    """Short-lived token -> (long_lived_token, expires_at). Valid ~60 days."""
    r = httpx.get(
        f"{GRAPH_URL}/access_token",
        params={
            "grant_type": "ig_exchange_token",
            "client_secret": settings.instagram_app_secret,
            "access_token": short_token,
        },
        timeout=15,
    )
    r.raise_for_status()
    body = r.json()
    expires_at = datetime.now(timezone.utc) + timedelta(seconds=body["expires_in"])
    return body["access_token"], expires_at


def refresh_long_lived(token: str) -> tuple[str, datetime]:
    """Refresh a long-lived token and return its new expiry time."""
    try:
        r = httpx.get(
            f"{GRAPH_URL}/refresh_access_token",
            params={"grant_type": "ig_refresh_token", "access_token": token},
            timeout=15,
        )
    except httpx.HTTPError as e:
        log.error("Network error refreshing Instagram token (%s)", type(e).__name__)
        raise InstagramError("Could not reach Instagram to refresh the connection.") from e

    safe_body = _safe_response_body(r, token)
    if not r.is_success:
        log.error("Instagram token refresh error %s: %s", r.status_code, safe_body)
        raise InstagramError("Instagram could not refresh the connection. Try again.")

    try:
        body = r.json()
        new_token = body["access_token"]
        expires_in = body["expires_in"]
        if (
            not isinstance(new_token, str)
            or not new_token
            or isinstance(expires_in, bool)
            or not isinstance(expires_in, (int, float))
            or expires_in <= 0
        ):
            raise ValueError("Invalid token refresh response")
    except (ValueError, KeyError, TypeError):
        log.error("Invalid Instagram token refresh response %s: %s", r.status_code, safe_body)
        raise InstagramError("Instagram returned an invalid token refresh response.")

    try:
        expires_at = datetime.now(timezone.utc) + timedelta(seconds=expires_in)
    except (OverflowError, ValueError):
        log.error("Invalid Instagram token refresh response %s: %s", r.status_code, safe_body)
        raise InstagramError("Instagram returned an invalid token refresh response.")
    return new_token, expires_at


def get_profile(token: str) -> dict:
    r = httpx.get(
        f"{GRAPH_URL}/me",
        params={"fields": "user_id,username,account_type", "access_token": token},
        timeout=15,
    )
    r.raise_for_status()
    return r.json()


# ----------------------------------------------------------- publishing

def _call(method: str, path: str, token: str, **kwargs) -> dict:
    try:
        r = httpx.request(
            method,
            f"{GRAPH_URL}/{path}",
            headers={"Authorization": f"Bearer {token}"},
            timeout=30,
            **kwargs,
        )
    except httpx.HTTPError as e:
        log.error("Network error calling Instagram %s: %s", path, e)
        raise InstagramError("Could not reach Instagram. Try again in a moment.") from e

    if not r.is_success:
        log.error("Instagram error %s on %s: %s", r.status_code, path, r.text)
        try:
            err = r.json().get("error", {})
            msg = err.get("error_user_msg") or err.get("message") or "Request rejected."
        except ValueError:
            msg = "Request rejected."
        raise InstagramError(f"Instagram said: {msg}")
    return r.json()


def create_image_container(ig_id: str, token: str, image_url: str, caption: str) -> str:
    """Step 1: tell Instagram to fetch the image and prepare a post. Returns the container ID."""
    body = _call("POST", f"{ig_id}/media", token, json={"image_url": image_url, "caption": caption})
    return body["id"]


def wait_until_ready(container_id: str, token: str, tries: int = 15, delay: float = 2.0) -> None:
    """Step 2: poll the container until Instagram has finished processing it."""
    for _ in range(tries):
        try:
            status = _call("GET", container_id, token, params={"fields": "status_code"})
        except InstagramError:
            # Status check failed; try publishing anyway and let Instagram say if it's not ready.
            return
        code = status.get("status_code")
        if code in ("FINISHED", "PUBLISHED"):
            return
        if code in ("ERROR", "EXPIRED"):
            raise InstagramError(
                f"Instagram could not process the image (status {code}). "
                "Check that it is a JPEG with a normal photo shape."
            )
        time.sleep(delay)
    raise InstagramError("Instagram took too long to process the image. Try again.")


def publish_container(ig_id: str, token: str, container_id: str) -> str:
    """Step 3: publish the prepared container. Returns the Instagram media ID."""
    body = _call("POST", f"{ig_id}/media_publish", token, json={"creation_id": container_id})
    return body["id"]


def get_permalink(media_id: str, token: str) -> str | None:
    try:
        return _call("GET", media_id, token, params={"fields": "permalink"}).get("permalink")
    except InstagramError:
        return None


def subscribe_account(ig_id: str, token: str, fields: str = "comments,messages") -> dict:
    """Subscribe an Instagram account to webhook fields without logging its token or URL."""
    try:
        response = httpx.post(
            f"{GRAPH_URL}/{ig_id}/subscribed_apps",
            params={"subscribed_fields": fields, "access_token": token},
            timeout=30,
        )
    except httpx.HTTPError as e:
        log.error("Network error subscribing Instagram webhook fields (%s)", type(e).__name__)
        raise InstagramError("Could not reach Instagram to subscribe webhook fields.") from e

    if not response.is_success:
        log.error("Instagram webhook subscription failed (status %s)", response.status_code)
        raise InstagramError("Instagram could not subscribe this account to webhook fields.")

    try:
        body = response.json()
    except ValueError as e:
        log.error("Invalid Instagram webhook subscription response (status %s)", response.status_code)
        raise InstagramError("Instagram returned an invalid webhook subscription response.") from e
    if not isinstance(body, dict):
        log.error("Invalid Instagram webhook subscription response (status %s)", response.status_code)
        raise InstagramError("Instagram returned an invalid webhook subscription response.")
    return body


def reply_to_comment(comment_id: str, token: str, message: str) -> str:
    """Reply publicly to an Instagram comment and return the new comment ID."""
    try:
        response = httpx.post(
            f"{GRAPH_URL}/{quote(comment_id, safe='')}/replies",
            headers={"Authorization": f"Bearer {token}"},
            data={"message": message},
            timeout=30,
        )
    except httpx.HTTPError as e:
        log.error("Network error replying to Instagram comment (%s)", type(e).__name__)
        raise InstagramError("Could not confirm the Instagram reply status.") from e

    if not response.is_success:
        log.error("Instagram comment reply failed (status %s)", response.status_code)
        raise InstagramError("Instagram did not accept the comment reply.")

    try:
        body = response.json()
    except ValueError as e:
        log.error("Invalid Instagram comment reply response (status %s)", response.status_code)
        raise InstagramError("Instagram returned an invalid comment reply response.") from e

    reply_id = body.get("id") if isinstance(body, dict) else None
    if not isinstance(reply_id, str) or not reply_id:
        log.error("Invalid Instagram comment reply response (status %s)", response.status_code)
        raise InstagramError("Instagram returned an invalid comment reply response.")
    return reply_id


def send_direct_message(
    ig_account_id: str, customer_id: str, token: str, message: str
) -> str:
    """Send a text DM and return Instagram's message ID."""
    if len(message.encode("utf-8")) > 1000:
        raise InstagramError("Instagram messages must be 1000 UTF-8 bytes or fewer.")

    try:
        response = httpx.post(
            f"{GRAPH_URL}/{quote(ig_account_id, safe='')}/messages",
            headers={"Authorization": f"Bearer {token}"},
            json={"recipient": {"id": customer_id}, "message": {"text": message}},
            timeout=30,
        )
    except httpx.HTTPError as error:
        log.error("Network error sending Instagram DM (%s)", type(error).__name__)
        raise InstagramError(
            "Could not confirm whether Instagram sent this message. Check the conversation before retrying."
        ) from error

    if not response.is_success:
        log.error("Instagram direct message failed (status %s)", response.status_code)
        raise InstagramError("Instagram did not accept the message. Check the reply window and connection.")

    try:
        body = response.json()
    except ValueError as error:
        log.error("Invalid Instagram direct message response (status %s)", response.status_code)
        raise InstagramError(
            "Instagram may have sent the message, but its response could not be confirmed. Check the conversation before retrying."
        ) from error

    message_id = body.get("message_id") if isinstance(body, dict) else None
    if not isinstance(message_id, str) or not message_id:
        log.error("Instagram direct message response had no message ID (status %s)", response.status_code)
        raise InstagramError(
            "Instagram may have sent the message, but its response could not be confirmed. Check the conversation before retrying."
        )
    return message_id
