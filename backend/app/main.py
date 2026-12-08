from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from app.config import settings
from app.routers import auth, inbox, inventory, posts, session, webhooks
from app.storage import UPLOAD_DIR

# Tables are created by Alembic migrations now (alembic upgrade head), not at startup.
app = FastAPI(title="EStoreBuddy API")

app.add_middleware(
    SessionMiddleware,
    secret_key=settings.session_secret or settings.state_secret,
    session_cookie="estorebuddy_session",
    max_age=60 * 60 * 24 * 14,  # 14 days
    same_site="lax",
    https_only=settings.public_base_url.startswith("https"),
)

app.include_router(auth.router)
app.include_router(session.router)
app.include_router(inbox.router)
app.include_router(inventory.router)
app.include_router(posts.router)
app.include_router(webhooks.router)

# Public on purpose: Instagram downloads the image from here when we publish.
app.mount("/media", StaticFiles(directory=UPLOAD_DIR), name="media")


@app.get("/health")
def health():
    return {"status": "ok"}
