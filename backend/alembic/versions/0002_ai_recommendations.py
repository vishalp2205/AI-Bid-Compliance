"""add ai_recommendations table (Phase 3)

Revision ID: 0002_ai_recommendations
Revises: 0001_initial
Create Date: 2026-09-01
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = '0002_ai_recommendations'
down_revision = '0001_initial'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'ai_recommendations',
        sa.Column('id', sa.String(length=36), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.Column('bid_id', sa.String(length=36), nullable=False),
        sa.Column('ai_suggested_decision', sa.String(length=32), nullable=False),
        sa.Column('confidence', sa.Numeric(precision=4, scale=3), nullable=False),
        sa.Column('summary', sa.Text(), nullable=False),
        sa.Column('key_concerns_json', sa.Text(), nullable=True),
        sa.Column('citations_json', sa.Text(), nullable=True),
        sa.Column('model_provider', sa.String(length=40), nullable=True),
        sa.Column('model_name', sa.String(length=120), nullable=True),
        sa.Column('generation_mode', sa.String(length=20), nullable=False),
        sa.Column('rule_pack_version', sa.String(length=40), nullable=True),
        sa.Column('generated_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['bid_id'], ['bids.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    with op.batch_alter_table('ai_recommendations', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_ai_recommendations_bid_id'), ['bid_id'], unique=True)


def downgrade() -> None:
    with op.batch_alter_table('ai_recommendations', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_ai_recommendations_bid_id'))
    op.drop_table('ai_recommendations')
