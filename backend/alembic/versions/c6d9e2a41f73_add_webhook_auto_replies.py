"""add webhook auto-reply processing fields

Revision ID: c6d9e2a41f73
Revises: f4b8c2d9a731
Create Date: 2026-12-08 10:40:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c6d9e2a41f73"
down_revision: Union[str, None] = "f4b8c2d9a731"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("webhook_events", sa.Column("reply_text", sa.Text(), nullable=True))
    op.add_column(
        "webhook_events",
        sa.Column("instagram_reply_id", sa.String(length=64), nullable=True),
    )
    op.add_column(
        "webhook_events",
        sa.Column("processing_started_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        op.f("ix_webhook_events_status"),
        "webhook_events",
        ["status"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_webhook_events_status"), table_name="webhook_events")
    op.drop_column("webhook_events", "processing_started_at")
    op.drop_column("webhook_events", "instagram_reply_id")
    op.drop_column("webhook_events", "reply_text")
