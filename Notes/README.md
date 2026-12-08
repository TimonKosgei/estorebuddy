# EStoreBuddy Repository Guide

EStoreBuddy is a local-first social-commerce dashboard for Kenyan small businesses selling through Instagram. It combines a React dashboard, a FastAPI backend, PostgreSQL, Instagram OAuth and publishing APIs, an APScheduler worker, and Instagram webhook receivers.

The application is designed around merchant-owned products and variants, an Instagram professional account, and scheduled or immediate Instagram image posts.

## Repository Layout

```text
EStoreBuddy
|-- backend
|   |-- app
|   |   |-- main.py             FastAPI application and route registration
|   |   |-- config.py           Pydantic settings loaded from backend/.env
|   |   |-- db.py               SQLAlchemy engine and database sessions
|   |   |-- models.py           Database entities
|   |   |-- deps.py             Session-based merchant authentication
|   |   |-- security.py         Fernet token encryption and OAuth state signing
|   |   |-- instagram.py        Instagram OAuth, publishing, and webhook API client
|   |   |-- storage.py          Uploaded image directory
|   |   |-- worker.py           Standalone APScheduler process
|   |   |-- jobs               Scheduled background jobs
|   |   |-- routers            FastAPI route modules
|   |   |-- services            Publishing, AI replies, and inbox notifications
|   |   `-- tools              Webhook test and subscription utilities
|   |-- alembic                 Database migration configuration and revisions
|   |-- uploads                 Publicly served uploaded JPEG files
|   |-- .env.example            Required and optional environment variable template
|   `-- requirements.txt        Python dependencies
|-- frontend/dashboard
|   |-- src
|   |   |-- App.jsx             Session gate and OAuth error handling
|   |   |-- Login.jsx           Instagram connection screen
|   |   |-- Shell.jsx           Navigation and overview
|   |   |-- Inbox.jsx           Live comment and direct-message inbox
|   |   |-- Inventory.jsx       Product and variant management
|   |   |-- Posts.jsx           Post history and composer
|   |   |-- PostComposer.jsx    Immediate and scheduled publishing form
|   |   |-- ContentCalendar.jsx Monthly calendar and agenda
|   |   |-- CalendarDayPanel.jsx Day details and cancel/schedule controls
|   |   |-- api.js             Same-origin backend API helpers
|   |   `-- nairobiTime.js     Fixed UTC+3 Kenya date and time utilities
|   |-- vite.config.js          Vite server and backend proxy
|   `-- package.json            React/Vite dependencies and scripts
|-- Notes                       Development tasks and project documentation
|-- Photos                      Local image samples
`-- README.md                   Short run and webhook instructions
```

Generated dependencies and local data are intentionally excluded from source control by `.gitignore`: Python virtual environments, `node_modules`, build output, `.env` files, and `backend/uploads`.

## Technology Stack

- **Frontend:** React 18, Vite 6, and Tailwind CSS 4.
- **Backend:** FastAPI, Pydantic Settings, SQLAlchemy 2, and Alembic.
- **Database:** PostgreSQL with `psycopg`; UUID keys and JSONB webhook payloads.
- **Instagram:** Instagram Login OAuth and the Instagram Graph API.
- **Worker:** APScheduler `BlockingScheduler`.
- **Security:** Fernet for access-token encryption and `itsdangerous` signed OAuth state.

## Local Development

Create the PostgreSQL database and configure `backend/.env` from `backend/.env.example`.

Run the backend:

```powershell
cd C:\Users\timon\Documents\EStore\backend
.\venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

Run the background worker:

```powershell
cd C:\Users\timon\Documents\EStore\backend
.\venv\Scripts\python.exe -m app.worker
```

Run the React dashboard:

```powershell
cd C:\Users\timon\Documents\EStore\frontend\dashboard
npm run dev
```

In development, Vite serves the dashboard on port 5173 and proxies `/api`, `/auth`, `/health`, `/media`, and `/webhooks` to FastAPI on port 8000.

To expose the dashboard and media URLs to Instagram and Meta, start ngrok:

```powershell
ngrok http 5173
```

Set `PUBLIC_BASE_URL` to the public HTTPS ngrok URL and set Meta callback URLs to that same origin.

Apply database migrations from `backend`:

```powershell
.\venv\Scripts\python.exe -m alembic upgrade head
```

The migration chain creates the initial merchant/account/product schema, adds post scheduling and webhook mapping, then adds comment-reply and direct-message inbox tables.

## Configuration

`backend/app/config.py` loads these settings from `backend/.env`.

| Setting | Purpose |
| --- | --- |
| `DATABASE_URL` | PostgreSQL SQLAlchemy connection URL |
| `PUBLIC_BASE_URL` | Public HTTPS origin used for Instagram callbacks and uploaded image URLs |
| `INSTAGRAM_APP_ID` | Instagram Login app/client ID |
| `INSTAGRAM_APP_SECRET` | Instagram Login app secret |
| `TOKEN_ENCRYPTION_KEY` | Fernet key used to encrypt and decrypt Instagram access tokens |
| `STATE_SECRET` | Signs short-lived Instagram OAuth state values |
| `SESSION_SECRET` | Signs the dashboard session cookie; falls back to `STATE_SECRET` when omitted |
| `META_APP_SECRET` | Optional Meta App Secret candidate for webhook signature verification |
| `WEBHOOK_VERIFY_TOKEN` | Private token used during Meta webhook verification |
| `GEMINI_API_KEY` | Google AI Studio key used to generate Instagram comment replies |

Generate a Fernet key and session secret with:

```powershell
.\venv\Scripts\python.exe -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
.\venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(32))"
```

Do not commit `backend/.env`. Access tokens are stored in PostgreSQL only as Fernet ciphertext.

## Authentication and Sessions

The dashboard is not a username/password login. Merchants connect an Instagram professional account through OAuth.

1. The React login page links to `GET /auth/instagram/login`.
2. FastAPI creates a signed, ten-minute OAuth state value and redirects to Instagram.
3. Instagram redirects to `/auth/instagram/callback`.
4. FastAPI validates the state, exchanges the authorization code, upgrades the token to a long-lived token, and reads the Instagram profile.
5. A `Merchant` is created for a new Instagram account, or an existing `SocialAccount` token is refreshed.
6. The merchant UUID is stored in a signed, fourteen-day Starlette session cookie.
7. Protected `/api` routes resolve that session to the merchant and reject missing or invalid sessions with HTTP 401.

OAuth is also the mechanism used to renew the `SocialAccount.access_token_enc` value. A reconnect updates an existing account instead of creating a duplicate.

## Database Model

### Merchant

Represents one logged-in business. Each merchant may have social accounts and owns products and posts.

### SocialAccount

Represents a connected Instagram professional account. It stores:

- Instagram account ID and username
- The encrypted long-lived access token
- Token expiry
- Granted scopes
- Merchant ownership

The unique pair `(channel, external_id)` prevents a duplicate account row.

### Product

A sellable product with name, description, category, kind, and active status. Products are either:

- `standard`: can have multiple size/color variants and restockable quantities
- `one_off`: exactly one variant and stock limited to 0 or 1

`is_active` controls whether a product is returned and linked to new posts; it is not a destructive delete flag.

### ProductVariant

A specific sellable version of a product. It stores:

- SKU
- Optional size
- Optional color
- Nonnegative KES price
- Nonnegative stock quantity
- Most recent stock confirmation time

Inventory status is calculated by the API:

- `sold`: one-off item with stock 0
- `out`: restockable item with stock 0
- `low`: restockable item with stock 5 or fewer
- `in`: normal positive stock

The frontend warns after a variant's stock has not been updated for 14 days.

### PublishedMedia

Represents both immediate and scheduled publishing attempts. It stores the uploaded JPEG name, optional product link, caption, status, platform media ID, permalink, schedule, attempt count, and timestamps.

Statuses:

- `SCHEDULED`: waiting for the worker
- `PUBLISHING`: claimed by a worker
- `PUBLISHED`: successfully sent to Instagram
- `FAILED`: no safe retry or the retry limit was reached
- `CANCELLED`: cancelled by the merchant before publication

### InstagramConversation and InstagramMessage

Each connected Instagram account has one conversation per customer Instagram-scoped ID. Messages are stored in chronological order and deduplicated by Meta's message ID. The current inbox displays the last six digits of that scoped ID as a customer label because messaging webhook payloads do not include a username.

The latest inbound message opens the standard 24-hour reply window. The API checks that window again when sending; it does not implement the separate Click-to-Direct-ad or human-agent extensions.

### WebhookEvent

Stores raw comment and message webhook deliveries for deduplication and comment processing. It has a unique deduplication key, account and field metadata, JSONB payload, processing status, generated reply text and Instagram reply ID, error text, and processing timestamps. Message events are persisted into the conversation tables during webhook receipt and marked processed immediately.

The raw payload can contain customer personal data. It should be purged by a data-retention process before the system is used in production.

## Backend API

### Health

- `GET /health`: returns `{"status":"ok"}`

### Authentication and session

- `GET /auth/instagram/login`
- `GET /auth/instagram/callback`
- `POST /auth/instagram/deauthorize`
- `POST /auth/instagram/delete`
- `GET /api/me`
- `POST /api/logout`

The deauthorization and deletion routes currently acknowledge Meta requests but do not perform account deletion or deauthorization cleanup.

### Inventory

- `GET /api/products`: active merchant products and variants
- `POST /api/products`: create a product and one or more variants
- `PATCH /api/products/{product_id}`: update product metadata or active status
- `POST /api/products/{product_id}/variants`: add a variant
- `PATCH /api/variants/{variant_id}`: update price or stock

All inventory mutations are scoped to the current merchant. IDs owned by another merchant return not-found responses.

### Posts

- `GET /api/posts`: latest 20 posts, or a date-ranged and capped post list
- `POST /api/posts`: upload and immediately publish or schedule a JPEG
- `POST /api/posts/{post_id}/cancel`: cancel a scheduled post
- `GET /media/{filename}`: serve uploaded images publicly

### Inbox

- `GET /api/inbox/comments`: recent comments and reply outcomes for the logged-in merchant's Instagram accounts
- `GET /api/inbox/conversations`: recent direct-message threads and reply-window status
- `GET /api/inbox/conversations/{conversation_id}/messages`: message history
- `POST /api/inbox/conversations/{conversation_id}/messages`: send a text reply (up to 1000 UTF-8 bytes)
- `GET /api/inbox/events`: authenticated server-sent events for inbox changes

Inbox events use PostgreSQL `LISTEN/NOTIFY`, so webhook changes and worker comment status updates reach the dashboard without browser polling. DMs can only be sent during the standard 24-hour window after the customer's latest inbound message. A network timeout with an uncertain send result is surfaced with an instruction to check Instagram before retrying.

The post API validates:

- JWT-free merchant sessions
- Connected and unexpired Instagram account
- JPEG content and an 8 MB maximum
- Caption length up to 2200 characters
- Optional product ownership and active status
- Schedule at least two minutes ahead
- Schedule no more than thirty days ahead
- Schedule before the Instagram token expires

Date-range queries use timezone-aware ISO 8601 values, effective post time, a 62-day maximum range, and a 200-row limit.

## Publishing Flow

Immediate and scheduled posts use the shared `app.services.publishing.publish_post` function.

1. Decrypt the social account's Instagram token.
2. Create an image container for the public `/media/<filename>` URL.
3. Poll up to fifteen times for container processing.
4. Publish the container.
5. Save the platform media ID.
6. Fetch the permalink when possible.
7. Mark the row `PUBLISHED` and set `published_at`.

Uploaded files are public because Instagram's servers must download the image. A post image therefore remains in `backend/uploads` even if publishing fails, and there is currently no orphan-file cleanup job.

## Background Worker

`python -m app.worker` starts a standalone blocking APScheduler process in the Africa/Nairobi timezone. It runs three jobs:

- Instagram token refresh at 03:00 Africa/Nairobi
- Due post publishing every minute
- Received comment processing and public reply generation every 15 seconds

### Token refresh

The worker checks Instagram accounts whose tokens expire within thirty days. It calls Instagram's refresh endpoint, encrypts the returned token, and updates the expiry. Expired accounts are logged and left for the merchant to reconnect.

The refresh behavior can be exercised directly:

```powershell
.\venv\Scripts\python.exe -m app.jobs.token_refresh [--dry-run] [--force]
```

### Scheduled publishing

The publishing job first marks stale `PUBLISHING` rows as interrupted failures. It then processes up to ten due posts at a time.

For each post:

1. Lock and claim it by changing status to `PUBLISHING`.
2. Commit before making the Instagram network call.
3. Reject it if the account or token is missing or expired.
4. Check the account's 100 published-posts-per-24-hours limit.
5. Publish using the shared publishing service.
6. Commit success or return it to the scheduled queue for retry.

Retries use the same post record. Retryable container/processing failures retry at five minutes after attempt one and fifteen minutes after attempt two, up to three attempts. Publishing errors that may have reached Instagram are not automatically retried.

Run a read-only due-post check:

```powershell
.\venv\Scripts\python.exe -m app.jobs.publish_due --dry-run
```

## Webhooks

Meta Instagram comment and message webhooks are received at `POST /webhooks/instagram`. The GET route supports Meta's verification handshake.

The receiver:

1. Reads the raw request bytes before JSON parsing.
2. Verifies `X-Hub-Signature-256` against `META_APP_SECRET` and `INSTAGRAM_APP_SECRET`.
3. Parses comment `changes` and message `messaging` items.
4. Builds a comment ID or message ID deduplication key, falling back to a payload hash.
5. Inserts each event with PostgreSQL `ON CONFLICT DO NOTHING`.
6. For comments, maps `value.media.id` through `PublishedMedia.platform_media_id` and stores the matching merchant and post IDs on the event.
7. For messages, upserts a conversation, stores/deduplicates the message, and marks the event processed.
8. Publishes a merchant-scoped PostgreSQL notification and returns.

The worker claims received comment events and processes them outside the webhook request. It only replies to comments mapped to a post linked to a product, and skips unmapped comments and comments authored by the connected Instagram account. Gemini must classify a comment as clearly asking about availability, stock, price, size, or color; unrelated, vague, delivery, and payment questions are ignored. It loads current product availability, asks Gemini for a short grounded response, then publicly posts the reply to Instagram. The generated text and Instagram reply ID are stored on the webhook event. Interrupted or uncertain reply attempts are not automatically retried, to avoid duplicate public replies.

The comment and product context are sent to Google Gemini when a reply is generated. Configure data-retention and privacy disclosures before using this with real customer data.

The dashboard's Instagram inbox uses server-sent events to refresh comments, linked post/product context, reply status, recent activity, and direct-message threads. Merchants can send text replies from individual DM threads while the standard 24-hour window is open. Spam moderation and duplicate-text detection remain separate follow-up work; duplicate webhook deliveries with the same Meta ID are deduplicated.

Configure Meta with:

- Callback URL: `https://<ngrok-domain>/webhooks/instagram`
- Verify token: the value of `WEBHOOK_VERIFY_TOKEN`

Subscribe all connected accounts to comments and messages:

```powershell
.\venv\Scripts\python.exe -m app.tools.subscribe_webhooks
```

For a real-account test, apply all migrations, reconnect Instagram to grant the comments and messaging permissions, subscribe the account, then start `python -m app.worker`. Set `GEMINI_API_KEY` if testing comment replies. For DMs, have another Instagram account send a message to the connected professional account; it should appear in the inbox from its webhook. The merchant can reply within 24 hours of the latest inbound message.

You can process one batch immediately from another backend terminal:

```powershell
.\venv\Scripts\python.exe -m app.jobs.process_webhooks
```

This command sends public replies for eligible received comments; use `--dry-run` to count pending events without replying.

Send a local signed sample:

```powershell
.\venv\Scripts\python.exe -m app.tools.send_test_webhook --field comments
.\venv\Scripts\python.exe -m app.tools.send_test_webhook --field messages --duplicate
```

Real webhook delivery depends on Meta app review, app mode, Advanced Access for comment permissions, and account permissions. Development-mode events may not arrive.

## Frontend Behavior

### Session gate

`App.jsx` calls `GET /api/me` at startup. A 401 becomes a logged-out state, while a network error shows a retry screen.

Instagram callback denials are passed through `?ig_error=...`, converted to a user-friendly login error, and removed from the browser URL.

### Overview

The overview shows connected Instagram channels and token expiry. It provides navigation to inventory and publishing.

### Inventory

Inventory supports product search, product creation, stock and price editing, regular variants, and one-off items. Duplicate size/color combinations are rejected by the backend.

### Posts

The reusable `PostComposer` validates JPEG selection, previews the image, lets the merchant select a product, write a caption, and either publish immediately or schedule in Africa/Nairobi time.

All schedule inputs are interpreted as UTC+3 without browser-timezone conversion.

### Content calendar

The content calendar loads an up-to-62-day range and groups posts using `scheduled_for`, then `published_at`, then `created_at`. Desktop displays a Monday-first month grid; mobile displays an agenda.

The day panel supports scheduling for today or future dates and cancelling scheduled posts.

## Kenya and Money Conventions

The UI formats prices as `KES` and the data model stores KES as PostgreSQL `NUMERIC(10,2)`. The frontend and worker treat schedule and display times as Africa/Nairobi (`UTC+3`, no daylight saving).

The login copy mentions M-Pesa, but M-Pesa payment processing is not implemented in the current code.

## Operational Notes

- FastAPI does not create database tables at startup. Run Alembic migrations.
- The API and worker are separate processes; both are needed for scheduled publishing.
- Start the worker only once per environment. Multiple workers rely on row locks and `skip_locked`.
- Long-running APScheduler state is in memory; use a real scheduler or distributed queue for production.
- No automated test suite or test scripts are included.
- The deauthorize/delete flows are placeholders. Data-retention and customer privacy handling for stored webhook and DM content still need production policies.
- `backend/uploads` and `frontend/dashboard/dist` are generated/local directories, not source data.
- Root and frontend ignore rules include `.env`, virtual environments, dependencies, build output, and generated files.
