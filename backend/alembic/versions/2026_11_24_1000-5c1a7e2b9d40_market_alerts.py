"""alertes de marché (Phase 5c)

Revision ID: 5c1a7e2b9d40
Revises: 255331a57806
Create Date: 2026-11-24 10:00:00

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = '5c1a7e2b9d40'
down_revision: Union[str, Sequence[str], None] = '255331a57806'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('market_alerts',
    sa.Column('id', sa.BigInteger(), nullable=False),
    sa.Column('user_id', sa.BigInteger(), nullable=True),
    sa.Column('symbol', sa.String(length=32), nullable=False),
    sa.Column('condition', sa.Enum('price_above', 'price_below', 'change_pct_up', 'change_pct_down', name='alert_condition', native_enum=False, create_constraint=True, length=32), nullable=False),
    sa.Column('threshold', sa.Numeric(precision=20, scale=8), nullable=False),
    sa.Column('status', sa.Enum('active', 'triggered', 'disabled', name='alert_status', native_enum=False, create_constraint=True, length=32), server_default='active', nullable=False),
    sa.Column('note', sa.String(length=200), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('last_checked_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('triggered_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('triggered_value', sa.Numeric(precision=20, scale=8), nullable=True),
    sa.Column('triggered_source', sa.String(length=32), nullable=True),
    sa.Column('triggered_market_time', sa.DateTime(timezone=True), nullable=True),
    sa.CheckConstraint('threshold > 0', name=op.f('ck_market_alerts_threshold_positive')),
    sa.CheckConstraint("status <> 'triggered' OR (triggered_at IS NOT NULL AND triggered_value IS NOT NULL AND triggered_source IS NOT NULL)", name=op.f('ck_market_alerts_triggered_has_observation')),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_market_alerts_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_market_alerts'))
    )
    op.create_index('ix_market_alerts_status', 'market_alerts', ['status'], unique=False)
    op.create_index(op.f('ix_market_alerts_user_id'), 'market_alerts', ['user_id'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_market_alerts_user_id'), table_name='market_alerts')
    op.drop_index('ix_market_alerts_status', table_name='market_alerts')
    op.drop_table('market_alerts')
