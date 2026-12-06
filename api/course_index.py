"""Build and query the pgvector course index."""

import asyncio
import hashlib
import logging
from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from ai_provider import AIUnavailable
from config import settings
from db import SessionLocal
from embeddings import embed, embedding_model
from models import Course, CourseEmbedding

log = logging.getLogger("api.course_index")


@dataclass(frozen=True)
class Document:
    course_id: str
    text: str
    content_hash: str


def course_document(course: Course) -> Document:
    content = f"{course.title}\n{course.description}\n{course.level}"
    return Document(course.id, content, hashlib.sha256(content.encode()).hexdigest())


async def reindex(course_ids: list[str] | None = None) -> int:
    model = embedding_model()
    with SessionLocal() as db:
        statement = select(Course, CourseEmbedding.model, CourseEmbedding.content_hash).outerjoin(CourseEmbedding)
        if course_ids is not None:
            statement = statement.where(Course.id.in_(course_ids))
        pending = []
        for course, indexed_model, hash_value in db.execute(statement):
            document = course_document(course)
            if indexed_model != model or hash_value != document.content_hash:
                pending.append(document)

    count = 0
    for offset in range(0, len(pending), 32):
        batch = pending[offset:offset + 32]
        vectors = await embed([doc.text for doc in batch])
        with SessionLocal() as db:
            for document, vector in zip(batch, vectors, strict=True):
                course = db.get(Course, document.course_id, with_for_update={"key_share": True})
                if course is None or course_document(course).content_hash != document.content_hash:
                    continue
                upsert = insert(CourseEmbedding).values(
                    course_id=document.course_id, model=model, content_hash=document.content_hash, embedding=vector,
                )
                db.execute(upsert.on_conflict_do_update(
                    index_elements=[CourseEmbedding.course_id],
                    set_={
                        "model": upsert.excluded.model, "content_hash": upsert.excluded.content_hash,
                        "embedding": upsert.excluded.embedding, "updated_at": func.now(),
                    },
                ))
                count += 1
            db.commit()
    return count


def refresh_best_effort(course_id: str) -> None:
    try:
        asyncio.run(reindex([course_id]))
    except AIUnavailable:
        log.warning("embedding unavailable for course %s; reindex can be retried", course_id)
    except Exception as error:
        log.warning("index update failed for course %s (%s)", course_id, type(error).__name__)


def search_catalog(db: Session, vector: list[float], limit: int) -> list[dict]:
    if not any(vector):
        return []
    distance = CourseEmbedding.embedding.cosine_distance(vector)
    statement = (
        select(Course.id.label("course_id"), Course.title, Course.description, Course.credits, Course.level,
               (1 - distance).label("score"))
        .join(CourseEmbedding, CourseEmbedding.course_id == Course.id)
        .where(CourseEmbedding.model == embedding_model(), distance <= 1 - settings.search_min_score)
        .order_by(distance, Course.id).limit(limit)
    )
    return [dict(row) for row in db.execute(statement).mappings()]
