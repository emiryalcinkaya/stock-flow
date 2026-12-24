"""Allow only one open stock count per warehouse

Revision ID: 0007_one_open_count
Revises: 0006_count_system_quantity
Create Date: 2026-12-24
"""
import sqlalchemy as sa
from alembic import op

revision = "0007_one_open_count"
down_revision = "0006_count_system_quantity"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Duplicates may already exist. Keep the open count with the most counted
    # products (the newest on a tie) and cancel the others; their lines are kept.
    op.execute(
        """
        UPDATE stock_counts SET status = 'cancelled', completed_at = now()
        WHERE id IN (
            SELECT id FROM (
                SELECT c.id, row_number() OVER (
                    PARTITION BY c.warehouse_id
                    ORDER BY (
                        SELECT count(*) FROM stock_count_lines l
                        WHERE l.stock_count_id = c.id AND l.counted_quantity IS NOT NULL
                    ) DESC, c.id DESC
                ) AS position
                FROM stock_counts c
                WHERE c.status = 'open'
            ) ranked
            WHERE position > 1
        )
        """
    )
    op.create_index(
        "uq_stock_counts_one_open_per_warehouse",
        "stock_counts",
        ["warehouse_id"],
        unique=True,
        postgresql_where=sa.text("status = 'open'"),
    )


def downgrade() -> None:
    op.drop_index("uq_stock_counts_one_open_per_warehouse", table_name="stock_counts")
