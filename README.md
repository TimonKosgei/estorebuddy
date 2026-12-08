# EStoreBuddy

Development requires four processes:

1. Backend API, from `backend\`: `.\venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000`
2. Background worker, from `backend\`: `.\venv\Scripts\python.exe -m app.worker`
3. Dashboard, from `frontend\dashboard\`: `npm run dev`
4. Public Instagram callback tunnel: `ngrok http 5173`

## Webhooks

In the Meta dashboard, set the callback URL to `https://<ngrok-domain>/webhooks/instagram`
and the Verify Token to the value of `WEBHOOK_VERIFY_TOKEN`. Subscribe to the `comments`
and `messages` fields, then run `.\venv\Scripts\python.exe -m app.tools.subscribe_webhooks`
from `backend\`. Set `META_APP_SECRET` and `WEBHOOK_VERIFY_TOKEN` in `backend\.env` first.
Meta states the app must be Live, with Advanced Access for comments, to receive real
notifications; real events may not arrive in development mode.

The worker processes eligible comment replies every 15 seconds. For comments mapped to
posts linked to a product, Gemini generates a context-based reply and the worker posts it publicly. Set
`GEMINI_API_KEY` in `backend\.env` and reconnect the Instagram account after adding the
`instagram_business_manage_comments` and `instagram_business_manage_messages` permissions.
Messages and comments on posts not linked
to a product are not auto-replied to.

The dashboard's Instagram inbox receives comment and direct-message updates through
webhooks and PostgreSQL server-sent events. Merchants can read individual DM conversations
and send text replies during Meta's standard 24-hour messaging window. Run
`.\venv\Scripts\python.exe -m alembic upgrade head` from `backend\` to apply the DM tables.
Spam moderation and duplicate-text detection are not implemented.
