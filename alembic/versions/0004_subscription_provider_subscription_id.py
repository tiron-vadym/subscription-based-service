"""add provider_subscription_id to subscription

Revision ID: 0004_subscr_provider_id
Revises: 0003_payment_email_task_id
Create Date: 2026-05-06 00:00:00.000000

"""

from alembic import op
import sqlalchemy as sa


revision = "0004_subscr_provider_id"
down_revision = "0003_payment_email_task_id"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "subscription",
        sa.Column("provider_subscription_id", sa.String(length=255), nullable=True),
    )
    op.create_index(
        op.f("ix_subscription_provider_subscription_id"),
        "subscription",
        ["provider_subscription_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_subscription_provider_subscription_id"), table_name="subscription")
    op.drop_column("subscription", "provider_subscription_id")

