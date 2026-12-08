"""map webhook events to published posts

Revision ID: f4b8c2d9a731
Revises: e9c138a4a832
Create Date: 2026-12-08 10:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "f4b8c2d9a731"
down_revision: Union[str, None] = "e9c138a4a832"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "webhook_events",
        sa.Column("merchant_id", sa.UUID(), nullable=True),
    )
    op.add_column(
        "webhook_events",
        sa.Column("published_media_id", sa.UUID(), nullable=True),
    )
    op.create_foreign_key(
        op.f("fk_webhook_events_merchant_id_merchants"),
        "webhook_events",
        "merchants",
        ["merchant_id"],
        ["merchant_id"],
    )
    op.create_foreign_key(
        op.f("fk_webhook_events_published_media_id_published_media"),
        "webhook_events",
        "published_media",
        ["published_media_id"],
        ["media_id"],
    )
    op.create_index(
        op.f("ix_webhook_events_merchant_id"),
        "webhook_events",
        ["merchant_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_webhook_events_published_media_id"),
        "webhook_events",
        ["published_media_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_published_media_platform_media_id"),
        "published_media",
        ["platform_media_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_published_media_platform_media_id"),
        table_name="published_media",
    )
    op.drop_index(
        op.f("ix_webhook_events_published_media_id"),
        table_name="webhook_events",
    )
    op.drop_index(
        op.f("ix_webhook_events_merchant_id"),
        table_name="webhook_events",
    )
    op.drop_constraint(
        op.f("fk_webhook_events_published_media_id_published_media"),
        "webhook_events",
        type_="foreignkey",
    )
    op.drop_constraint(
        op.f("fk_webhook_events_merchant_id_merchants"),
        "webhook_events",
        type_="foreignkey",
    )
    op.drop_column("webhook_events", "published_media_id")
    op.drop_column("webhook_events", "merchant_id")
