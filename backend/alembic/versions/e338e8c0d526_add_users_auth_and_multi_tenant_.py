"""add users auth and multi tenant isolation

Revision ID: e338e8c0d526
Revises: dda50e8fac30
Create Date: 2026-12-10 06:37:35.596106

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'e338e8c0d526'
down_revision: Union[str, None] = 'dda50e8fac30'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'users',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('email', sa.String(length=255), nullable=False),
        sa.Column('hashed_password', sa.String(length=255), nullable=False),
        sa.Column('is_active', sa.Boolean(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_users_email'), 'users', ['email'], unique=True)

    op.create_table(
        'refresh_tokens',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('jti', sa.String(length=64), nullable=False),
        sa.Column('token_hash', sa.String(length=128), nullable=False),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('revoked_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_refresh_tokens_jti'), 'refresh_tokens', ['jti'], unique=True)
    op.create_index(op.f('ix_refresh_tokens_user_id'), 'refresh_tokens', ['user_id'], unique=False)
    op.create_index('ix_refresh_tokens_user_revoked', 'refresh_tokens', ['user_id', 'revoked_at'], unique=False)

    # Multi-tenant isolation columns (nullable to preserve legacy pre-auth rows without data loss)
    op.add_column('business_state', sa.Column('owner_id', sa.Integer(), nullable=True))
    op.create_index(op.f('ix_business_state_owner_id'), 'business_state', ['owner_id'], unique=True)
    op.create_foreign_key(
        'fk_business_state_owner_id', 'business_state', 'users', ['owner_id'], ['id'], ondelete='CASCADE'
    )

    op.add_column('game_days', sa.Column('owner_id', sa.Integer(), nullable=True))
    op.drop_constraint(op.f('game_days_day_number_key'), 'game_days', type_='unique')
    op.create_index(op.f('ix_game_days_owner_id'), 'game_days', ['owner_id'], unique=False)
    op.create_unique_constraint('uq_game_days_owner_day', 'game_days', ['owner_id', 'day_number'])
    op.create_foreign_key(
        'fk_game_days_owner_id', 'game_days', 'users', ['owner_id'], ['id'], ondelete='CASCADE'
    )

    op.add_column('products', sa.Column('owner_id', sa.Integer(), nullable=True))
    op.drop_constraint(op.f('products_name_key'), 'products', type_='unique')
    op.drop_constraint(op.f('products_sku_key'), 'products', type_='unique')
    op.create_index(op.f('ix_products_owner_id'), 'products', ['owner_id'], unique=False)
    op.create_unique_constraint('uq_products_owner_name', 'products', ['owner_id', 'name'])
    op.create_unique_constraint('uq_products_owner_sku', 'products', ['owner_id', 'sku'])
    op.create_foreign_key(
        'fk_products_owner_id', 'products', 'users', ['owner_id'], ['id'], ondelete='CASCADE'
    )

    op.add_column('stores', sa.Column('owner_id', sa.Integer(), nullable=True))
    op.create_index(op.f('ix_stores_owner_id'), 'stores', ['owner_id'], unique=False)
    op.create_foreign_key(
        'fk_stores_owner_id', 'stores', 'users', ['owner_id'], ['id'], ondelete='CASCADE'
    )


def downgrade() -> None:
    op.drop_constraint('fk_stores_owner_id', 'stores', type_='foreignkey')
    op.drop_index(op.f('ix_stores_owner_id'), table_name='stores')
    op.drop_column('stores', 'owner_id')

    op.drop_constraint('fk_products_owner_id', 'products', type_='foreignkey')
    op.drop_constraint('uq_products_owner_sku', 'products', type_='unique')
    op.drop_constraint('uq_products_owner_name', 'products', type_='unique')
    op.drop_index(op.f('ix_products_owner_id'), table_name='products')
    op.create_unique_constraint(op.f('products_sku_key'), 'products', ['sku'])
    op.create_unique_constraint(op.f('products_name_key'), 'products', ['name'])
    op.drop_column('products', 'owner_id')

    op.drop_constraint('fk_game_days_owner_id', 'game_days', type_='foreignkey')
    op.drop_constraint('uq_game_days_owner_day', 'game_days', type_='unique')
    op.drop_index(op.f('ix_game_days_owner_id'), table_name='game_days')
    op.create_unique_constraint(op.f('game_days_day_number_key'), 'game_days', ['day_number'])
    op.drop_column('game_days', 'owner_id')

    op.drop_constraint('fk_business_state_owner_id', 'business_state', type_='foreignkey')
    op.drop_index(op.f('ix_business_state_owner_id'), table_name='business_state')
    op.drop_column('business_state', 'owner_id')

    op.drop_index('ix_refresh_tokens_user_revoked', table_name='refresh_tokens')
    op.drop_index(op.f('ix_refresh_tokens_user_id'), table_name='refresh_tokens')
    op.drop_index(op.f('ix_refresh_tokens_jti'), table_name='refresh_tokens')
    op.drop_table('refresh_tokens')

    op.drop_index(op.f('ix_users_email'), table_name='users')
    op.drop_table('users')
