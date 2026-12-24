"""Remember the system quantity at the moment a product is counted

Revision ID: 0006_count_system_quantity
Revises: 0005_operations
Create Date: 2026-12-24
"""
import sqlalchemy as sa
from alembic import op

revision = "0006_count_system_quantity"
down_revision = "0005_operations"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Stays empty for lines that were counted before this column existed.
    op.add_column("stock_count_lines", sa.Column("system_quantity", sa.Numeric(12, 3), nullable=True))


def downgrade() -> None:
    op.drop_column("stock_count_lines", "system_quantity")
