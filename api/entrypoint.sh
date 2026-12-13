#!/bin/sh
# Start-up (DEP-01): migrations, then demo data (or the production admin), then one uvicorn process.
set -eu
alembic upgrade head
python seed_data.py
exec uvicorn main:app --host 0.0.0.0 --port 8000 --workers 1
