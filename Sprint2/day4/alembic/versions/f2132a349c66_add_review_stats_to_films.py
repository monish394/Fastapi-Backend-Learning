"""add_review_stats_to_films

Revision ID: f2132a349c66
Revises: 42eca7fb33fd
Create Date: 2026-10-14 04:14:37.940039

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'f2132a349c66'
down_revision: Union[str, Sequence[str], None] = '42eca7fb33fd'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column('films', sa.Column('review_count', sa.Integer(), server_default='0', nullable=False))
    op.add_column('films', sa.Column('average_rating', sa.Float(), server_default='0.0', nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column('films', 'average_rating')
    op.drop_column('films', 'review_count')
