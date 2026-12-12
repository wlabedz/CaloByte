"""add recipe presentation fields

Revision ID: 328fcb9f6a2c
Revises: f73a65ade9cb
Create Date: 2026-12-12 14:40:47.392300

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = '328fcb9f6a2c'
down_revision: Union[str, Sequence[str], None] = 'f73a65ade9cb'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column('products', sa.Column('unit_weights', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=False))
    op.add_column('recipes', sa.Column('name_en', sa.String(length=200), nullable=True))
    op.add_column('recipes', sa.Column('image_url', sa.String(length=500), nullable=True))
    op.add_column('recipes', sa.Column('ingredients', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'[]'::jsonb"), nullable=False))
    op.add_column('recipes', sa.Column('meal_types', postgresql.ARRAY(sa.Text()), server_default=sa.text("'{}'::text[]"), nullable=False))
    op.add_column('recipes', sa.Column('unit_weights', postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=False))
    op.add_column('recipes', sa.Column('macros_estimated', sa.Boolean(), server_default=sa.text('false'), nullable=False))


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column('recipes', 'macros_estimated')
    op.drop_column('recipes', 'unit_weights')
    op.drop_column('recipes', 'meal_types')
    op.drop_column('recipes', 'ingredients')
    op.drop_column('recipes', 'image_url')
    op.drop_column('recipes', 'name_en')
    op.drop_column('products', 'unit_weights')
