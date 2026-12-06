"""Catalog recommendations, with deterministic and OpenAI-backed modes."""

import logging
from pathlib import Path
from time import monotonic
from typing import Annotated, Literal, TypedDict

from pydantic import Field, StringConstraints

from ai_provider import require_live_key, structured
from config import settings
from embeddings import WORDS, mock_embedding
from schemas import CamelInput, CamelModel

log = logging.getLogger("api.ai")
PROMPT = Path(__file__).with_name("prompts").joinpath("advisor.md").read_text(encoding="utf-8")
MOCK_MODEL = "mock-advisor"
MAX_CANDIDATES = 24
COMMON_WORDS = {"and", "the", "for", "with", "about", "want", "learn", "хочу", "для", "как", "изучить"}


class Candidate(TypedDict):
    id: str
    title: str
    description: str
    credits: int
    level: str


class Interests(CamelInput):
    interests: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)]


class Recommendation(CamelInput):
    course_id: str = Field(min_length=1, max_length=64)
    reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]


class AdvisorOutput(CamelInput):
    recommendations: list[Recommendation] = Field(min_length=1, max_length=5)


class Recommendations(CamelModel):
    recommendations: list[Recommendation]
    mode: Literal["mock", "live"]
    model: str


def rank(interests: str, candidates: list[Candidate]) -> list[Candidate]:
    keywords = {word for word in WORDS.findall(interests.casefold()) if len(word) > 1 and word not in COMMON_WORDS}
    query = mock_embedding(" ".join(sorted(keywords)))

    def order(course: Candidate) -> tuple[int, float, str]:
        course_text = f"{course['title']} {course['description']} {course['level']}"
        similarity = sum(left * right for left, right in zip(query, mock_embedding(course_text), strict=True))
        matched = keywords.intersection(WORDS.findall(course_text.casefold()))
        return -len(matched), -similarity, course["id"]

    return sorted(candidates, key=order)[:MAX_CANDIDATES]


async def advise(interests: str, candidates: list[Candidate]) -> Recommendations:
    started = monotonic()
    model = MOCK_MODEL if settings.ai_mode == "mock" else settings.openai_model
    if settings.ai_mode == "live":
        require_live_key()
    try:
        ranked = rank(interests, candidates)
        if not ranked:
            recommendations = []
        elif settings.ai_mode == "mock":
            response = AdvisorOutput(recommendations=[
                Recommendation(course_id=course["id"], reason=f"Explore {course['title']} at the {course['level']} level.")
                for course in ranked[:3]
            ])
            recommendations = response.recommendations
        else:
            allowed = {course["id"] for course in ranked}

            def eligible(result: AdvisorOutput) -> bool:
                ids = {item.course_id for item in result.recommendations}
                return ids <= allowed and len(ids) == len(result.recommendations)

            courses = [{**course, "description": course["description"][:600]} for course in ranked]
            result = await structured("recommend", AdvisorOutput, PROMPT, {"courses": courses},
                                      {"interests": interests}, eligible)
            recommendations = result.recommendations
        return Recommendations(recommendations=recommendations, mode=settings.ai_mode, model=model)
    finally:
        if settings.ai_mode == "mock":
            log.info("recommend model=%s duration_ms=%d tokens=0", model, (monotonic() - started) * 1000)
