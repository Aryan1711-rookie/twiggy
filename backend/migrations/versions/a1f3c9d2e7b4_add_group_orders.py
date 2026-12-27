"""add group orders

Revision ID: a1f3c9d2e7b4
Revises: ce8f61fb1fe8
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "a1f3c9d2e7b4"
down_revision: Union[str, Sequence[str], None] = "ce8f61fb1fe8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "group_orders",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("host_user_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("restaurant_id", sa.String(10), sa.ForeignKey("restaurants.id"), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_group_orders_host_user_id", "group_orders", ["host_user_id"])
    op.create_table(
        "group_contributions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("group_id", sa.Uuid(), sa.ForeignKey("group_orders.id", ondelete="CASCADE"), nullable=False),
        sa.Column("guest_name", sa.String(30), nullable=False),
        sa.Column("dish_id", sa.String(10), sa.ForeignKey("dishes.id"), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("quantity > 0", name="ck_group_contribution_quantity"),
    )
    op.create_index("ix_group_contributions_group_id", "group_contributions", ["group_id"])


def downgrade() -> None:
    op.drop_table("group_contributions")
    op.drop_table("group_orders")
