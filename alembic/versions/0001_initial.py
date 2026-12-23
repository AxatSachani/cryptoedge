"""initial schema"""

import sqlalchemy as sa

from alembic import op

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "trades",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("title", sa.String(160), nullable=False),
        sa.Column("symbol", sa.String(40), nullable=False),
        sa.Column("direction", sa.String(5), nullable=False),
        sa.Column("leverage", sa.Float(), nullable=False),
        sa.Column("quantity", sa.Float(), nullable=False),
        sa.Column("entry_price", sa.Float(), nullable=False),
        sa.Column("commission_rate", sa.Float(), nullable=False),
        sa.Column("funding_rate", sa.Float(), nullable=False),
        sa.Column("funding_periods", sa.Integer(), nullable=False),
        sa.Column("stop_losses", sa.JSON(), nullable=False),
        sa.Column("targets", sa.JSON(), nullable=False),
        sa.Column("include_entry_fee", sa.Boolean(), nullable=False),
        sa.Column("include_exit_fee", sa.Boolean(), nullable=False),
        sa.Column("include_funding", sa.Boolean(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("usdt_inr_rate", sa.Float(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_trades_updated_at", "trades", ["updated_at"])
    op.create_table(
        "fx_rates",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("base", sa.String(12), nullable=False),
        sa.Column("quote", sa.String(12), nullable=False),
        sa.Column("rate", sa.Float(), nullable=False),
        sa.Column("source", sa.String(80), nullable=False),
        sa.Column("fetched_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_fx_rates_pair_time", "fx_rates", ["base", "quote", "fetched_at"])


def downgrade():
    op.drop_index("ix_fx_rates_pair_time", table_name="fx_rates")
    op.drop_table("fx_rates")
    op.drop_index("ix_trades_updated_at", table_name="trades")
    op.drop_table("trades")
