"""harden catalog constraints (FR-03, FR-07, API-06)

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-13 18:00:00.000000

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0004"
down_revision: str | Sequence[str] | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

COURSE_ID_PATTERN = r"^[a-z0-9]+(-[a-z0-9]+)*$"


def upgrade() -> None:
    # E-mails are stored in lower case (FR-03).
    op.execute("UPDATE students SET email = lower(email) WHERE email <> lower(email)")
    op.execute("UPDATE users SET email = lower(email) WHERE email <> lower(email)")
    op.create_check_constraint(op.f("students_email_check"), "students", "email = lower(email)")
    op.create_check_constraint(op.f("users_email_check"), "users", "email = lower(email)")
    op.add_column(
        "users",
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )

    # Course rules (FR-07).
    op.create_check_constraint(
        op.f("courses_id_check"),
        "courses",
        f"id ~ '{COURSE_ID_PATTERN}' AND char_length(id) <= 64",
    )
    op.create_check_constraint(op.f("courses_title_check"), "courses", "char_length(title) BETWEEN 3 AND 120")
    op.create_check_constraint(op.f("courses_description_check"), "courses", "char_length(description) <= 2000")
    op.create_check_constraint(
        op.f("courses_level_check"), "courses", "level IN ('beginner', 'intermediate', 'advanced')"
    )

    # Indexes on filter / sort fields and on enrolled_at (API-06).
    op.create_index(op.f("courses_level_idx"), "courses", ["level"])
    op.create_index(op.f("courses_is_elective_idx"), "courses", ["is_elective"])
    op.create_index(op.f("courses_likes_idx"), "courses", ["likes"])
    op.create_index(op.f("courses_title_idx"), "courses", ["title"])
    op.create_index(op.f("enrollments_enrolled_at_idx"), "enrollments", ["enrolled_at"])


def downgrade() -> None:
    op.drop_index(op.f("enrollments_enrolled_at_idx"), table_name="enrollments")
    op.drop_index(op.f("courses_title_idx"), table_name="courses")
    op.drop_index(op.f("courses_likes_idx"), table_name="courses")
    op.drop_index(op.f("courses_is_elective_idx"), table_name="courses")
    op.drop_index(op.f("courses_level_idx"), table_name="courses")
    op.drop_constraint(op.f("courses_level_check"), "courses", type_="check")
    op.drop_constraint(op.f("courses_description_check"), "courses", type_="check")
    op.drop_constraint(op.f("courses_title_check"), "courses", type_="check")
    op.drop_constraint(op.f("courses_id_check"), "courses", type_="check")
    op.drop_column("users", "created_at")
    op.drop_constraint(op.f("users_email_check"), "users", type_="check")
    op.drop_constraint(op.f("students_email_check"), "students", type_="check")
