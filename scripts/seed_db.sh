#!/usr/bin/env bash
# Seeds the database from starting-point/LoopCasts/ (real LoopCasts export).
# Assumes the stack is already up (docker compose up -d) and mysql is healthy.
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.."

docker compose exec -T api python -m app.seed
