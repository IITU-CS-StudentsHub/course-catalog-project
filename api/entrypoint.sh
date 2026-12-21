#!/bin/sh
# Start-up (DEP-01): migrations, then demo data (or the production admin), then one uvicorn process.
set -eu
alembic upgrade head
python seed_data.py
if [ "${AI_MODE:-mock}" = mock ]; then
    python reindex.py
else
    python reindex.py || true
fi
set -- uvicorn main:app --host 0.0.0.0 --port 8000 --workers 1
if [ "${ENV:-development}" = production ]; then
    # Uvicorn's request and WebSocket access lines include query strings.
    set -- "$@" --no-access-log --log-level warning
fi
exec "$@"
