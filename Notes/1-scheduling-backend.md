# TASK 1 OF 2: SCHEDULING BACKEND (this is the only task to do now)

The backend lives in the backend\ subfolder. Run every Python command from inside backend\ using its venv (backend\venv). Use PowerShell/Windows-compatible commands.

You are helping me build EStoreBuddy, a social-commerce assistant for Kenyan small businesses on Instagram. I am a student; keep changes small, readable and well commented. Work step by step. Do NOT touch the frontend in this task. Do NOT edit .env. Do NOT print or log tokens, secrets, request URLs or headers. Do NOT run any alembic command and do NOT touch the database: I will generate and run the migration myself after you finish.

IMPORTANT: this task is the BACKEND scheduling work only. It is NOT the content calendar and has no prerequisite check. The scheduling pieces (scheduled_for, cancel endpoint, publish_due job) do not exist yet: creating them is the job.

## What already exists (read these first)
- app/models.py: `PublishedMedia` (media_id, merchant_id, account_id, product_id nullable, platform_media_id, caption, image_filename, permalink, status "PUBLISHED" or "FAILED", error, created_at)
- app/routers/posts.py: GET /api/posts, and POST /api/posts which saves an uploaded JPEG to UPLOAD_DIR, builds the public image URL from settings.public_base_url + /media/<file>, then calls instagram.create_image_container, wait_until_ready, publish_container and get_permalink, and records the result
- app/instagram.py: those four functions, plus InstagramError
- app/jobs/token_refresh.py and app/worker.py: an existing APScheduler BlockingScheduler worker with a run_token_refresh() wrapper that opens and closes its own SessionLocal(). Follow this exact pattern.
- app/security.py: decrypt(); app/deps.py: get_current_merchant

## The task: let merchants schedule a post for later
Keep "publish now" behaving exactly as it does today (same response shape, same statuses). Add scheduling on top.

### 1. Model changes (app/models.py, PublishedMedia only)
Add: `scheduled_for` (DateTime(timezone=True), nullable, indexed), `attempts` (Integer, not null, default 0 AND server_default="0"), `last_attempt_at` (DateTime(timezone=True), nullable), `published_at` (DateTime(timezone=True), nullable). Document the status values in a comment: SCHEDULED, PUBLISHING, PUBLISHED, FAILED, CANCELLED. Do not rename or remove existing columns.

### 2. Shared publishing logic (new file app/services/publishing.py, plus app/services/__init__.py)
Move the 3-step Instagram publish sequence out of posts.py into `publish_post(db, post, account) -> None` so the web request and the worker use the same code. It must set post.platform_media_id, post.permalink, post.status = "PUBLISHED" and post.published_at = now (UTC) on success. Define `class PublishError(Exception)` with a `retryable: bool` attribute:
- failures in create_image_container or wait_until_ready -> retryable=True (nothing has been posted yet)
- a failure in publish_container -> retryable=False, because the post may actually exist on Instagram even if the response was lost
- get_permalink failure is ignored, as today.
Make the immediate POST /api/posts path use this function, with identical behaviour and error messages to today.

### 3. API changes (app/routers/posts.py)
- POST /api/posts accepts an optional form field `scheduled_for` (ISO 8601 string WITH a timezone offset, e.g. 2026-12-05T18:30:00+03:00). If absent: publish immediately as now. If present: parse it, convert to UTC, and validate: at least 2 minutes in the future, at most 30 days ahead, and BEFORE the account's token_expires_at (otherwise the job could not publish). Return 400 with a plain-English message for each failure. Save the image as today, create the row with status "SCHEDULED", and return it with the same response shape as other posts.
- New POST /api/posts/{post_id}/cancel: only the owner's posts, only when status is "SCHEDULED", set status "CANCELLED". Return 404 if not found, 409 if the post is not in a cancellable state.
- Add `scheduled_for`, `attempts` and `published_at` to the dict returned by _out().

### 4. Worker job (new file app/jobs/publish_due.py)
`publish_due_posts(db, dry_run=False) -> dict` returning counts {"due": n, "published": n, "retried": n, "failed": n, "deferred": n, "recovered": n}.
- First, RECOVERY: any row with status "PUBLISHING" and last_attempt_at older than 10 minutes becomes "FAILED" with error "Interrupted while publishing. Check Instagram before retrying." NEVER auto-republish these.
- Claim due rows: status == "SCHEDULED" and scheduled_for <= now, ordered by scheduled_for, limit 10, using `.with_for_update(skip_locked=True)`. For each: set status "PUBLISHING", attempts += 1, last_attempt_at = now, and COMMIT before calling Instagram (so a crash leaves a recoverable PUBLISHING row).
- Skip if the token is already expired: mark FAILED with "Your Instagram connection expired. Reconnect Instagram."
- Daily limit: define a constant INSTAGRAM_DAILY_PUBLISH_LIMIT = 100 with a comment: Meta's docs list 100 API-published posts per 24-hour moving period, so check it before release. Count rows for that account with status "PUBLISHED" and published_at within the last 24 hours. If at the limit, put the row back to "SCHEDULED", set scheduled_for = now + 15 minutes, reduce attempts by 1 (this was not a real attempt), and count it as deferred.
- Call publish_post. On success: committed as PUBLISHED. On PublishError with retryable=True and attempts < 3: status back to "SCHEDULED", scheduled_for = now + 5 minutes (after attempt 1) or now + 15 minutes (after attempt 2), keep the error text, count as retried. Otherwise (non-retryable, or attempts exhausted, or any unexpected exception): status "FAILED" with a clear error. For a non-retryable failure the error must say: "Publishing may have partly succeeded. Check Instagram before retrying."
- Commit PER POST; one failure must never block or roll back the others.
- Log one clear line per post (post id, outcome). Never log tokens, captions or URLs.
- dry_run=True only reports what is due, changing nothing.
- CLI like token_refresh: `python -m app.jobs.publish_due [--dry-run]`, printing the summary.

### 5. Worker (app/worker.py)
Add a job running publish_due_posts every minute: id "publish_due_posts", max_instances=1, coalesce=True, misfire_grace_time=60, using the same open-session / try / except / finally-close wrapper pattern as run_token_refresh. Keep the existing token job unchanged.

### Rules
- No new environment variables and no new settings.
- Match the existing code style: type hints, short docstrings, the logging pattern already in use.
- Before editing, read the files above and give me a 6-line plan. If anything differs from what I described, tell me before changing it.
- When finished, run `python -m compileall -q app`, then give me: (a) the list of files changed or added, (b) the exact new column definitions you added to the model, and (c) a reminder that I must now run `alembic revision --autogenerate` and `alembic upgrade head` before testing.
