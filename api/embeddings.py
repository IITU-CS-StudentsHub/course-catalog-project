"""Deterministic, keyless embeddings for mock mode."""

import hashlib
import math
import re
from collections.abc import Callable

from openai import AsyncOpenAI

from ai_provider import AIUnavailable, InvalidAIResponse, request_ai
from config import settings

WORDS = re.compile(r"\w+")
MOCK_MODEL = "mock-hash-v1"


def mock_embedding(text: str) -> list[float]:
    vector = [0.0] * settings.embedding_dimensions
    for word in WORDS.findall(text.casefold()):
        digest = hashlib.blake2b(word.encode(), digest_size=8).digest()
        value = int.from_bytes(digest, "big")
        vector[(value >> 1) % len(vector)] += 1 if value & 1 else -1
    length = math.sqrt(sum(weight * weight for weight in vector))
    return [weight / length for weight in vector] if length else vector


def embedding_model() -> str:
    return MOCK_MODEL if settings.ai_mode == "mock" else settings.openai_embedding_model


async def embed(texts: list[str]) -> list[list[float]]:
    if not texts or settings.ai_mode == "mock":
        return [mock_embedding(text) for text in texts]

    model = embedding_model()

    async def execute(client: AsyncOpenAI, record: Callable[[int], None]) -> list[list[float]]:
        response = await client.embeddings.create(
            model=model, input=texts, dimensions=settings.embedding_dimensions, encoding_format="float",
        )
        if response.usage:
            record(response.usage.total_tokens)
        vectors = sorted(response.data, key=lambda entry: entry.index)
        if [entry.index for entry in vectors] != list(range(len(texts))) or any(
            len(entry.embedding) != settings.embedding_dimensions
            or not all(math.isfinite(value) for value in entry.embedding)
            or not any(entry.embedding) for entry in vectors
        ):
            raise InvalidAIResponse
        return [entry.embedding for entry in vectors]

    try:
        return await request_ai("embed", model, execute)
    except InvalidAIResponse:
        raise AIUnavailable from None
