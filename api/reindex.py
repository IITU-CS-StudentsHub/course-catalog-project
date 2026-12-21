"""Rebuild missing or stale course and lesson transcript vectors for the configured AI mode."""

import asyncio

from ai_provider import AIUnavailable
from course_index import reindex
from logs import setup_logging
from transcripts import reindex_all as reindex_transcripts


async def run() -> tuple[int, int]:
    return await reindex(), await reindex_transcripts()


if __name__ == "__main__":
    setup_logging()
    try:
        courses_indexed, transcripts_indexed = asyncio.run(run())
    except AIUnavailable:
        raise SystemExit("The embedding provider is unavailable. Check the server-side AI settings.") from None
    print(f"Indexed {courses_indexed} courses and {transcripts_indexed} lesson transcripts.")
