"""décisions Finny Guard (Solana Devnet)

Revision ID: 7b4e9c1d2a35
Revises: 6a3d1f0c7b21
Create Date: 2026-11-29 06:00:00

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = '7b4e9c1d2a35'
down_revision: Union[str, Sequence[str], None] = '6a3d1f0c7b21'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('guard_decisions',
    sa.Column('id', sa.BigInteger(), nullable=False),
    sa.Column('request_id', sa.String(length=36), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('allocations', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('rationale', sa.Text(), nullable=True),
    sa.Column('python_status', sa.String(length=16), nullable=False),
    sa.Column('python_reasons', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('state', sa.Enum('pending', 'confirmed', 'failed', name='chain_state', native_enum=False, create_constraint=True, length=32), nullable=False),
    sa.Column('chain_status', sa.String(length=16), nullable=True),
    sa.Column('chain_reasons', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    sa.Column('chain_max_asset_bps', sa.Integer(), nullable=True),
    sa.Column('policy_version', sa.BigInteger(), nullable=True),
    sa.Column('decision_hash', sa.String(length=64), nullable=True),
    sa.Column('chain_time', sa.DateTime(timezone=True), nullable=True),
    sa.Column('program_id', sa.String(length=44), nullable=False),
    sa.Column('policy_address', sa.String(length=44), nullable=False),
    sa.Column('nonce', sa.String(length=20), nullable=False),
    sa.Column('decision_address', sa.String(length=44), nullable=True),
    sa.Column('signature', sa.String(length=88), nullable=True),
    sa.Column('last_valid_block_height', sa.BigInteger(), nullable=True),
    sa.Column('error', sa.String(length=300), nullable=True),
    sa.CheckConstraint("(state = 'confirmed') = (chain_status IS NOT NULL)", name=op.f('ck_guard_decisions_confirmed_has_chain_status')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_guard_decisions')),
    sa.UniqueConstraint('request_id', name=op.f('uq_guard_decisions_request_id'))
    )


def downgrade() -> None:
    op.drop_table('guard_decisions')
