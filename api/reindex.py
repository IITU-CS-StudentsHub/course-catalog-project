"""Rebuild missing or stale course vectors for the configured AI mode."""

import asyncio

from ai_provider import AIUnavailable
from course_index import reindex
from logs import setup_logging

if __name__ == "__main__":
    setup_logging()
    try:
        indexed = asyncio.run(reindex())
    except AIUnavailable:
        raise SystemExit("The embedding provider is unavailable. Check the server-side AI settings.") from None
    print(f"Indexed {indexed} courses.")
