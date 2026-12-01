# TASK 3A: WEBHOOK RECEIVER FOUNDATION (Instagram comments and messages). Do ONLY this task.

The backend lives in backend\. Run Python commands from backend\ using its venv (backend\venv). Use PowerShell/Windows-compatible commands. Do NOT edit .env (you may edit .env.example), do NOT touch the database, do NOT run alembic (I will generate and run the migration myself), do NOT print or log tokens, secrets, request URLs, headers, or webhook payload bodies. I am a student: keep changes small, readable and well commented.

This task only RECEIVES and STORES webhook events. It must NOT send any reply, message, or comment yet.

## What already exists (read these first)
- app/config.py (pydantic-settings `settings`), app/db.py, app/models.py, app/security.py (encrypt/decrypt), app/deps.py
- app/instagram.py: Instagram client (GRAPH_URL = https://graph.instagram.com), SCOPES list, InstagramError, _call helper (Bearer header), logging of httpx already silenced
- app/main.py includes routers; frontend\dashboard\vite.config.js proxies /api, /auth, /health, /media to http://127.0.0.1:8000 (ngrok points at the Vite dev server on port 5173)
- app/jobs and app/worker.py exist (do not change them)

## Verified facts from Meta's docs (use exactly this)
- Verification request: GET with query params hub.mode=subscribe, hub.challenge=<int>, hub.verify_token=<our token>. We must check the token matches ours and respond 200 with the hub.challenge value as plain text.
- Event delivery: POST with JSON body {object, entry[]}, signed with HMAC-SHA256 of the RAW request bytes, sent in header `X-Hub-Signature-256` as `sha256=<hex>`. Verify over the raw bytes BEFORE parsing JSON.
- Which secret signs the payload for our app is not certain: Meta's webhook docs point to the Meta App Secret (App settings > Basic), which is DIFFERENT from the Instagram App Secret we already use (Instagram > API setup > Business login settings). So verify against BOTH candidates and accept if either matches.
- Subscribing an Instagram account to webhook fields (Instagram Login): POST https://graph.instagram.com/<IG_ACCOUNT_ID>/subscribed_apps with query parameters `subscribed_fields=comments,messages` and `access_token=<the account's Instagram user token>`. The `comments` field needs the permission instagram_business_manage_comments.

## Build
1. app/config.py: add two OPTIONAL settings (default None so the app still boots without them): `meta_app_secret: str | None` and `webhook_verify_token: str | None`. Add the two variable NAMES (empty values, with a short comment on where each comes from) to backend\.env.example.

2. app/instagram.py: add `instagram_business_manage_comments` and `instagram_business_manage_messages` to SCOPES (merchants must reconnect once to grant them; add a comment saying so). Add `subscribe_account(ig_id: str, token: str, fields: str = "comments,messages") -> dict` that makes the documented subscribed_apps POST, with the same error handling and safe logging as the other functions (never log the token or URL), returning the JSON response.

3. app/models.py: new model `WebhookEvent` (table "webhook_events"): event_id UUID pk default uuid4; dedup_key String(200) NOT NULL UNIQUE; object_type String(30) nullable; field String(40) nullable; ig_account_id String(64) nullable, indexed; raw_payload JSONB (postgresql dialect) NOT NULL; status String(20) NOT NULL default "RECEIVED" (values: RECEIVED, PROCESSED, IGNORED, FAILED); error Text nullable; received_at DateTime(timezone=True) NOT NULL default utcnow; processed_at DateTime(timezone=True) nullable. Add a comment that raw_payload contains customer comment text, which is personal data under Kenya's Data Protection Act, so it must be purged on a schedule before real merchants use this.

4. New file app/routers/webhooks.py, router prefix "/webhooks", included in app/main.py:
   - GET /webhooks/instagram: the verification handshake. Compare hub.verify_token with settings.webhook_verify_token using hmac.compare_digest; if the setting is unset or they differ return 403; otherwise return PlainTextResponse(hub.challenge) with status 200. (FastAPI query params with dots need Query(alias="hub.mode"), Query(alias="hub.challenge"), Query(alias="hub.verify_token").)
   - POST /webhooks/instagram: read `await request.body()` FIRST. Verify X-Hub-Signature-256: split on "=", require algo "sha256", compute hmac.new(secret.encode(), raw_body, hashlib.sha256).hexdigest() for each candidate secret that is set (settings.meta_app_secret, settings.instagram_app_secret) and compare with hmac.compare_digest. If none matches: log one line "Webhook signature mismatch (body %d bytes)" and return 403. If one matches, log which settings NAME matched (e.g. "matched=meta_app_secret"), never the secret.
   - Then parse the JSON (return 400 if it is not valid JSON). For every item in each entry's "changes" list (use change["field"]) and each item in "messaging" (field = "messages"), build a dedup_key as best effort: "comment:<value.id>" for comment changes, "message:<message.mid>" for messages, otherwise "hash:" + sha256 of the canonical JSON of the item. Store one WebhookEvent row per item (object_type = body.get("object"), field, ig_account_id = entry["id"], raw_payload = the item) using PostgreSQL `insert(...).on_conflict_do_nothing(index_elements=["dedup_key"])` so duplicate deliveries are ignored. Log ONE line per item: field, whether it was new or a duplicate. Do not log payload contents.
   - Always return 200 with {"ok": true} quickly after storing (Meta retries slow or failing endpoints). Do no other processing.
   - Keep the route functions plain `def` (synchronous) except where you need `await request.body()`; use the existing SessionLocal/get_db pattern.

5. frontend\dashboard\vite.config.js: add '/webhooks' to the proxy list (same backend target). This is required because ngrok reaches the app through the Vite dev server.

6. New dev tools (add app/tools/__init__.py):
   - app/tools/send_test_webhook.py: `python -m app.tools.send_test_webhook [--field comments|messages] [--duplicate]` builds a SAMPLE payload of the documented shape ({"object":"instagram","entry":[{"id":"1234567890","time":<now>,"changes":[{"field":"comments","value":{"id":"TEST_COMMENT_1","text":"bei?","from":{"id":"999","username":"test_customer"},"media":{"id":"TEST_MEDIA_1"}}}]}]}), signs the exact bytes it sends with settings.meta_app_secret (fall back to instagram_app_secret if the first is unset), POSTs them to http://127.0.0.1:8000/webhooks/instagram with httpx, and prints the status code and body. With --duplicate it sends the same payload twice. Add a comment that this payload shape is ASSUMED until we capture a real one from Meta.
   - app/tools/subscribe_webhooks.py: `python -m app.tools.subscribe_webhooks` loops over SocialAccount rows with channel "instagram", decrypts each token, calls instagram.subscribe_account, and prints only the username and "ok" or the safe error message. Never print tokens.

7. README.md at the repo root: add a short "Webhooks" section with the Meta dashboard steps: set Callback URL to https://<ngrok>/webhooks/instagram and the Verify Token to the value of WEBHOOK_VERIFY_TOKEN, subscribe to the comments and messages fields, then run the subscribe tool. Note that Meta states apps must be Live (and Advanced Access for comments) to receive real notifications, so real events may not arrive in development mode.

## Rules
- No other behaviour changes. Match the existing code style (type hints, short docstrings, the logging pattern already used).
- Before editing, read the files above and give me a 6-line plan. If anything differs from what I described, tell me first.
- When finished run `python -m compileall -q app`, then give me: (a) files changed or added, (b) the WebhookEvent column definitions, (c) a reminder that I must add META_APP_SECRET and WEBHOOK_VERIFY_TOKEN to .env myself, run `alembic revision --autogenerate` and `alembic upgrade head`, and reconnect Instagram once for the new permissions.
