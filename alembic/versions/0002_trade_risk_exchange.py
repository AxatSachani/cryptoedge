"""trade risk and exchange metadata"""

import sqlalchemy as sa

from alembic import op

revision = "0002_trade_risk_exchange"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("trades", sa.Column("exchange", sa.String(40), nullable=False, server_default="manual"))
    op.add_column(
        "trades", sa.Column("margin_mode", sa.String(12), nullable=False, server_default="isolated")
    )
    op.add_column("trades", sa.Column("risk_amount", sa.Float(), nullable=True))


def downgrade():
    op.drop_column("trades", "risk_amount")
    op.drop_column("trades", "margin_mode")
    op.drop_column("trades", "exchange")
