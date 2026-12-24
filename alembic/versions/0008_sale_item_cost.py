"""Keep the purchase cost with each sale line

Revision ID: 0008_sale_item_cost
Revises: 0007_one_open_count
Create Date: 2026-12-24
"""
import sqlalchemy as sa
from alembic import op

revision = "0008_sale_item_cost"
down_revision = "0007_one_open_count"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("sale_items", sa.Column("unit_cost", sa.Numeric(10, 2), nullable=True))
    # Best available estimate for existing sales: the last purchase cost recorded
    # before the sale, or else the product's current cost price.
    op.execute(
        """
        UPDATE sale_items SET unit_cost = coalesce(
            (
                SELECT m.unit_cost FROM stock_movements m
                WHERE m.product_id = sale_items.product_id
                  AND m.unit_cost IS NOT NULL
                  AND m.created_at <= s.created_at
                ORDER BY m.created_at DESC, m.id DESC
                LIMIT 1
            ),
            p.cost_price
        )
        FROM sales s, products p
        WHERE s.id = sale_items.sale_id AND p.id = sale_items.product_id
        """
    )
    op.create_check_constraint("ck_sale_items_unit_cost_non_negative", "sale_items", "unit_cost >= 0")


def downgrade() -> None:
    op.drop_constraint("ck_sale_items_unit_cost_non_negative", "sale_items", type_="check")
    op.drop_column("sale_items", "unit_cost")
