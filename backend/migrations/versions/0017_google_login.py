"""Google identity on users.

Revision ID: 0017_google_login
Revises: 0016_price_alerts
"""
from alembic import op
import sqlalchemy as sa

revision = '0017_google_login'
down_revision = '0016_price_alerts'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('users', sa.Column('google_sub', sa.Text(), nullable=True))
    op.create_index('uq_users_google_sub', 'users', ['google_sub'], unique=True, postgresql_where=sa.text('google_sub IS NOT NULL'))


def downgrade():
    op.drop_index('uq_users_google_sub', table_name='users')
    op.drop_column('users', 'google_sub')
