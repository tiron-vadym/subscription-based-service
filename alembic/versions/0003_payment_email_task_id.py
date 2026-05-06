"""add success_email_task_id to payment

Revision ID: 0003_payment_email_task_id
Revises: 0002_seed_default_tiers
Create Date: 2026-05-05 12:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


revision = "0003_payment_email_task_id"
down_revision = "0002_seed_default_tiers"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "payment",
        sa.Column("success_email_task_id", sa.String(length=255), nullable=True)
    )
    op.create_index(
        op.f("ix_payment_success_email_task_id"),
        "payment",
        ["success_email_task_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_payment_success_email_task_id"), table_name="payment")
    op.drop_column("payment", "success_email_task_id")
