"""Enable pgvector and add the extra-feature tables (FX-01, FX-02).

Revision ID: 0006
Revises: 0005
"""

import sqlalchemy as sa
from pgvector.sqlalchemy import Vector

from alembic import op
from config import settings

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.add_column("lessons", sa.Column("transcript_text", sa.Text(), nullable=True))
    op.create_check_constraint(
        op.f("lessons_transcript_size_check"), "lessons",
        f"octet_length(transcript_text) <= {settings.transcript_max_kb * 1024}",
    )
    op.create_table(
        "favorites",
        sa.Column("student_id", sa.BigInteger(), sa.ForeignKey("students.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("course_id", sa.Text(), sa.ForeignKey("courses.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("favorites_course_id_idx", "favorites", ["course_id"])

    op.create_table(
        "reviews",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), primary_key=True),
        sa.Column("student_id", sa.BigInteger(), sa.ForeignKey("students.id", ondelete="CASCADE"), nullable=False),
        sa.Column("course_id", sa.Text(), sa.ForeignKey("courses.id", ondelete="CASCADE"), nullable=False),
        sa.Column("rating", sa.Integer(), nullable=False),
        sa.Column("comment", sa.Text(), nullable=False),
        sa.Column("is_hidden", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("student_id", "course_id"),
        sa.CheckConstraint("rating BETWEEN 1 AND 5", name=op.f("reviews_rating_check")),
        sa.CheckConstraint("char_length(comment) <= 1000", name=op.f("reviews_comment_length_check")),
    )
    op.create_index("reviews_course_id_idx", "reviews", ["course_id"])

    op.create_table(
        "tags",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), primary_key=True),
        sa.Column("slug", sa.Text(), unique=True, nullable=False),
        sa.Column("name", sa.Text(), unique=True, nullable=False),
        sa.CheckConstraint(
            "slug ~ '^[a-z0-9]+(-[a-z0-9]+)*$' AND char_length(slug) <= 40",
            name=op.f("tags_slug_check"),
        ),
        sa.CheckConstraint("char_length(name) BETWEEN 2 AND 40", name=op.f("tags_name_check")),
    )
    op.create_table(
        "course_tags",
        sa.Column("course_id", sa.Text(), sa.ForeignKey("courses.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("tag_id", sa.BigInteger(), sa.ForeignKey("tags.id", ondelete="CASCADE"), primary_key=True),
    )
    op.create_index("course_tags_tag_id_idx", "course_tags", ["tag_id"])

    op.create_table(
        "certificates",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), primary_key=True),
        sa.Column("code", sa.Text(), unique=True, nullable=False),
        sa.Column("student_id", sa.BigInteger(), sa.ForeignKey("students.id", ondelete="CASCADE"), nullable=False),
        sa.Column("course_id", sa.Text(), sa.ForeignKey("courses.id", ondelete="SET NULL"), nullable=True),
        sa.Column("student_name", sa.Text(), nullable=False),
        sa.Column("course_title", sa.Text(), nullable=False),
        sa.Column("issued_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("student_id", "course_id"),
    )
    op.create_index("certificates_course_id_idx", "certificates", ["course_id"])

    op.create_table(
        "course_embeddings",
        sa.Column("course_id", sa.Text(), sa.ForeignKey("courses.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("model", sa.Text(), nullable=False),
        sa.Column("content_hash", sa.Text(), nullable=False),
        sa.Column("embedding", Vector(settings.embedding_dimensions), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_table(
        "lesson_transcript_chunks",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), primary_key=True),
        sa.Column("lesson_id", sa.BigInteger(), sa.ForeignKey("lessons.id", ondelete="CASCADE"), nullable=False),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("start_seconds", sa.Integer(), nullable=False),
        sa.Column("end_seconds", sa.Integer(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("model", sa.Text(), nullable=False),
        sa.Column("content_hash", sa.Text(), nullable=False),
        sa.Column("embedding", Vector(settings.embedding_dimensions), nullable=False),
        sa.UniqueConstraint("lesson_id", "chunk_index"),
        sa.CheckConstraint("chunk_index >= 0", name=op.f("lesson_transcript_chunks_chunk_index_check")),
        sa.CheckConstraint(
            "start_seconds >= 0 AND end_seconds >= start_seconds",
            name=op.f("lesson_transcript_chunks_timecodes_check"),
        ),
    )


def downgrade() -> None:
    op.drop_table("lesson_transcript_chunks")
    op.drop_table("course_embeddings")
    op.drop_table("certificates")
    op.drop_table("course_tags")
    op.drop_table("tags")
    op.drop_table("reviews")
    op.drop_table("favorites")
    op.drop_constraint(op.f("lessons_transcript_size_check"), "lessons", type_="check")
    op.drop_column("lessons", "transcript_text")
    # The extension can predate this migration or be shared with other database objects.
