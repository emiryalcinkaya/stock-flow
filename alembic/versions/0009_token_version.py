"""Version access tokens so a password change can end sessions

Revision ID: 0009_token_version
Revises: 0008_sale_item_cost
Create Date: 2026-12-24
"""
import sqlalchemy as sa
from alembic import op

revision = "0009_token_version"
down_revision = "0008_sale_item_cost"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("token_version", sa.Integer(), nullable=False, server_default="0"))


def downgrade() -> None:
    op.drop_column("users", "token_version")
