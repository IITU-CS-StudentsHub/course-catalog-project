"""add course level

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-05 14:39:00.000000

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = '0002'
down_revision: str | Sequence[str] | None = '0001'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column('courses', sa.Column('level', sa.Text(), nullable=True))
    op.execute(
        "UPDATE courses SET level = CASE WHEN is_elective THEN 'beginner' "
        "ELSE 'intermediate' END"
    )
    op.alter_column('courses', 'level', nullable=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column('courses', 'level')
