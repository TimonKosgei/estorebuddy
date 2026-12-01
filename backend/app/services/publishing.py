"""Shared Instagram publishing flow for immediate and scheduled posts."""
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app import instagram
from app.config import settings
from app.models import PublishedMedia, SocialAccount
from app.security import decrypt


class PublishError(Exception):
    """Instagram publishing error, including whether retrying is safe."""

    def __init__(self, message: str, retryable: bool):
        super().__init__(message)
        self.retryable: bool = retryable


def publish_post(db: Session, post: PublishedMedia, account: SocialAccount) -> None:
    """Publish a post and update its result fields without committing."""
    db.add(post)
    token = decrypt(account.access_token_enc)

    try:
        container_id = instagram.create_image_container(
            account.external_id, token, _image_url(post), post.caption
        )
        instagram.wait_until_ready(container_id, token)
    except instagram.InstagramError as e:
        raise PublishError(str(e), retryable=True) from e

    try:
        media_id = instagram.publish_container(account.external_id, token, container_id)
    except instagram.InstagramError as e:
        raise PublishError(str(e), retryable=False) from e

    post.platform_media_id = media_id
    post.permalink = instagram.get_permalink(media_id, token)
    post.status = "PUBLISHED"
    post.published_at = datetime.now(timezone.utc)
    post.error = None


def _image_url(post: PublishedMedia) -> str:
    return f"{settings.public_base_url.rstrip('/')}/media/{post.image_filename}"
