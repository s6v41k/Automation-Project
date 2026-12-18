#!/usr/bin/env bash
# Restores the database from a dump made by the backup service.
#   scripts/db-restore.sh backups/loopcasts-20261218-030000.sql.gz
# This REPLACES the current data. The API is stopped while it runs.
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.."

file="${1:-}"
if [[ -z "$file" || ! -f "$file" ]]; then
  echo "usage: $0 <backup file>   (see: ls backups/)" >&2
  exit 1
fi
gzip -t "$file"

read -r -p "Replace the current database with $file? Type RESTORE to continue: " answer
[[ "$answer" == "RESTORE" ]] || { echo "Cancelled."; exit 1; }

docker compose stop api
# The dump drops and recreates every table, so this overwrites what is there.
gunzip -c "$file" | docker compose exec -T mysql sh -c 'MYSQL_PWD="$MYSQL_PASSWORD" mysql -u "$MYSQL_USER" "$MYSQL_DATABASE"'
docker compose start api
echo "Restored from $file."
