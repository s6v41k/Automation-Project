#!/usr/bin/env bash
# Full reset: wipes all containers/volumes, rebuilds, and reseeds from scratch.
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.."

docker compose down -v
docker compose up -d --build

echo "Waiting for mysql to become healthy..."
until [ "$(docker inspect -f '{{.State.Health.Status}}' "$(docker compose ps -q mysql)")" = "healthy" ]; do
  sleep 2
done

./scripts/seed_db.sh
