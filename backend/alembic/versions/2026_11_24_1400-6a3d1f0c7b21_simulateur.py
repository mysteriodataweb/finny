"""simulateur virtuel (Phase 6a)

Revision ID: 6a3d1f0c7b21
Revises: 5c1a7e2b9d40
Create Date: 2026-11-24 14:00:00

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = '6a3d1f0c7b21'
down_revision: Union[str, Sequence[str], None] = '5c1a7e2b9d40'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column('assets', 'asset_type', existing_type=sa.String(length=32), nullable=True)
    op.add_column('portfolio_transactions', sa.Column('observed_price', sa.Numeric(precision=20, scale=8), nullable=True))
    op.add_column('portfolio_transactions', sa.Column('realized_pnl', sa.Numeric(precision=20, scale=8), nullable=True))
    op.add_column('portfolio_transactions', sa.Column('status_reason', sa.Text(), nullable=True))
    op.create_check_constraint(op.f('ck_portfolio_transactions_protective_orders_sell_only'), 'portfolio_transactions',
                               "order_type IN ('market', 'limit') OR side = 'sell'")


def downgrade() -> None:
    op.drop_constraint(op.f('ck_portfolio_transactions_protective_orders_sell_only'), 'portfolio_transactions',
                       type_='check')
    op.drop_column('portfolio_transactions', 'status_reason')
    op.drop_column('portfolio_transactions', 'realized_pnl')
    op.drop_column('portfolio_transactions', 'observed_price')
    # Échoue s'il existe des actifs sans type : à nettoyer avant un retour arrière.
    op.alter_column('assets', 'asset_type', existing_type=sa.String(length=32), nullable=False)
