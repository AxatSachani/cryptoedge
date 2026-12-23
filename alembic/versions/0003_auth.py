"""user authentication"""

import sqlalchemy as sa

from alembic import op

revision = "0003_auth"
down_revision = "0002_trade_risk_exchange"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)
    op.add_column("trades", sa.Column("user_id", sa.Integer(), nullable=False, server_default="1"))
    op.create_index("ix_trades_user_id", "trades", ["user_id"])


def downgrade():
    op.drop_index("ix_trades_user_id", table_name="trades")
    op.drop_column("trades", "user_id")
    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")
