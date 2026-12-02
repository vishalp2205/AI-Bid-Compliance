#!/usr/bin/env bash
# One-command local start without Docker (SQLite + in-process jobs).
#   bash scripts/dev.sh
set -euo pipefail

cd "$(dirname "$0")/.."

export DATABASE_URL="${DATABASE_URL:-sqlite:///./codestrix.db}"
export LOG_PRETTY=1

cd backend

if [ ! -d .venv ]; then
  echo "Creating a virtual environment…"
  python3 -m venv .venv
fi
# shellcheck disable=SC1091
source .venv/bin/activate

pip install --quiet -r requirements.txt

alembic upgrade head
python -m seeds.run_seed

echo
echo "API      http://localhost:8000"
echo "Docs     http://localhost:8000/docs"
echo "Frontend run 'npm run dev' in ./frontend in another terminal"
echo
exec uvicorn app.main:app --reload --port 8000
