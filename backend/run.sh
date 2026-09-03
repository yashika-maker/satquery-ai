#!/usr/bin/env bash
# Start the SatQuery AI backend (http://localhost:8000, docs at /docs)
cd "$(dirname "$0")"
exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
