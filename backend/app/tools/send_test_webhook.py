"""Send a signed sample Instagram webhook to the local receiver."""
import argparse
import hashlib
import hmac
import json
import time

import httpx

from app.config import settings


def sample_payload(field: str) -> dict:
    now = int(time.time())
    if field == "comments":
        # This payload shape is ASSUMED until we capture a real one from Meta.
        item = {
            "field": "comments",
            "value": {
                "id": "TEST_COMMENT_1",
                "text": "bei?",
                "from": {"id": "999", "username": "test_customer"},
                "media": {"id": "TEST_MEDIA_1"},
            },
        }
        entry = {"id": "1234567890", "time": now, "changes": [item]}
    else:
        item = {
            "sender": {"id": "999"},
            "recipient": {"id": "1234567890"},
            "timestamp": now * 1000,
            "message": {"mid": "TEST_MESSAGE_1", "text": "bei?"},
        }
        entry = {"id": "1234567890", "time": now, "messaging": [item]}
    return {"object": "instagram", "entry": [entry]}


def main() -> None:
    parser = argparse.ArgumentParser(description="Send a signed sample webhook to the local receiver.")
    parser.add_argument("--field", choices=("comments", "messages"), default="comments")
    parser.add_argument("--duplicate", action="store_true", help="Send the same event twice.")
    args = parser.parse_args()

    secret = settings.meta_app_secret or settings.instagram_app_secret
    body = json.dumps(sample_payload(args.field), separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    digest = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    headers = {"X-Hub-Signature-256": f"sha256={digest}"}

    for _ in range(2 if args.duplicate else 1):
        try:
            response = httpx.post(
                "http://127.0.0.1:8000/webhooks/instagram",
                content=body,
                headers=headers,
                timeout=15,
            )
        except httpx.HTTPError:
            print("Could not reach the local webhook receiver.")
            return
        print(f"Status: {response.status_code}")
        print(response.text)


if __name__ == "__main__":
    main()
