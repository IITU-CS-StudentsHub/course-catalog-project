"""Track each account's course likes while preserving existing totals.

Revision ID: 0007
Revises: 0006
"""

import sqlalchemy as sa

from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "course_likes",
        sa.Column("course_id", sa.Text(), sa.ForeignKey("courses.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("user_id", sa.BigInteger(), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
    )
    op.create_index("course_likes_user_id_idx", "course_likes", ["user_id"])


def downgrade() -> None:
    op.drop_table("course_likes")
