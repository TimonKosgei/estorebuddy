"""add Instagram DM inbox

Revision ID: 0fd5b6a2c891
Revises: c6d9e2a41f73
Create Date: 2026-12-08 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0fd5b6a2c891"
down_revision: Union[str, None] = "c6d9e2a41f73"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "instagram_conversations",
        sa.Column("conversation_id", sa.UUID(), nullable=False),
        sa.Column("merchant_id", sa.UUID(), nullable=False),
        sa.Column("account_id", sa.UUID(), nullable=False),
        sa.Column("customer_id", sa.String(length=64), nullable=False),
        sa.Column("last_message_preview", sa.Text(), nullable=True),
        sa.Column("last_message_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_inbound_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["account_id"], ["social_accounts.account_id"]),
        sa.ForeignKeyConstraint(["merchant_id"], ["merchants.merchant_id"]),
        sa.PrimaryKeyConstraint("conversation_id"),
        sa.UniqueConstraint(
            "account_id",
            "customer_id",
            name="uq_instagram_conversations_account_customer",
        ),
    )
    op.create_index(
        op.f("ix_instagram_conversations_merchant_id"),
        "instagram_conversations",
        ["merchant_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_instagram_conversations_account_id"),
        "instagram_conversations",
        ["account_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_instagram_conversations_last_message_at"),
        "instagram_conversations",
        ["last_message_at"],
        unique=False,
    )
    op.create_table(
        "instagram_messages",
        sa.Column("message_id", sa.UUID(), nullable=False),
        sa.Column("conversation_id", sa.UUID(), nullable=False),
        sa.Column("platform_message_id", sa.String(length=200), nullable=True),
        sa.Column("direction", sa.String(length=10), nullable=False),
        sa.Column("text", sa.Text(), nullable=True),
        sa.Column("attachment_type", sa.String(length=30), nullable=True),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["conversation_id"], ["instagram_conversations.conversation_id"]
        ),
        sa.PrimaryKeyConstraint("message_id"),
        sa.UniqueConstraint(
            "platform_message_id",
            name="uq_instagram_messages_platform_id",
        ),
    )
    op.create_index(
        op.f("ix_instagram_messages_conversation_id"),
        "instagram_messages",
        ["conversation_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_instagram_messages_sent_at"),
        "instagram_messages",
        ["sent_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_instagram_messages_sent_at"), table_name="instagram_messages")
    op.drop_index(
        op.f("ix_instagram_messages_conversation_id"), table_name="instagram_messages"
    )
    op.drop_table("instagram_messages")
    op.drop_index(
        op.f("ix_instagram_conversations_last_message_at"),
        table_name="instagram_conversations",
    )
    op.drop_index(
        op.f("ix_instagram_conversations_account_id"),
        table_name="instagram_conversations",
    )
    op.drop_index(
        op.f("ix_instagram_conversations_merchant_id"),
        table_name="instagram_conversations",
    )
    op.drop_table("instagram_conversations")
