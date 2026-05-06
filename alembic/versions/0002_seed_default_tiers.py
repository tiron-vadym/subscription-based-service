"""seed default tiers

Revision ID: 0002_seed_default_tiers
Revises: 0001_initial
Create Date: 2026-05-03 00:00:00

"""
from alembic import op
import sqlalchemy as sa


revision = "0002_seed_default_tiers"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()

    bind.execute(
        sa.text(
            """
            INSERT INTO tier (name, monthly_price, weekly_price, description)
            SELECT CAST(:name AS varchar), CAST(:monthly_price AS double precision),
                   CAST(:weekly_price AS double precision), CAST(:description AS varchar)
            WHERE NOT EXISTS (SELECT 1 FROM tier WHERE name = CAST(:name AS varchar))
            """
        ),
        {
            "name": "Starter",
            "monthly_price": 5.0,
            "weekly_price": 2.0,
            "description": "Basic tier",
        },
    )

    bind.execute(
        sa.text(
            """
            INSERT INTO tier (name, monthly_price, weekly_price, description)
            SELECT CAST(:name AS varchar), CAST(:monthly_price AS double precision),
                   CAST(:weekly_price AS double precision), CAST(:description AS varchar)
            WHERE NOT EXISTS (SELECT 1 FROM tier WHERE name = CAST(:name AS varchar))
            """
        ),
        {
            "name": "Pro",
            "monthly_price": 12.0,
            "weekly_price": 5.0,
            "description": "Pro tier",
        },
    )


def downgrade() -> None:
    bind = op.get_bind()
    bind.execute(sa.text("DELETE FROM tier WHERE name IN ('Starter', 'Pro')"))
