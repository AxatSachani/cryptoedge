"""journal execution result"""

import sqlalchemy as sa

from alembic import op

revision = "0004_journal_result"
down_revision = "0003_auth"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("trades", sa.Column("status", sa.String(12), nullable=False, server_default="OPEN"))
    op.add_column("trades", sa.Column("actual_exit_price", sa.Float(), nullable=True))
    op.add_column("trades", sa.Column("realized_pnl", sa.Float(), nullable=True))


def downgrade():
    op.drop_column("trades", "realized_pnl")
    op.drop_column("trades", "actual_exit_price")
    op.drop_column("trades", "status")
