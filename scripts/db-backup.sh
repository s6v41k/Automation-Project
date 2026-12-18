#!/bin/sh
# Runs inside the `backup` container: dump the database every BACKUP_INTERVAL_HOURS,
# keep BACKUP_KEEP_DAYS days of dumps, and mark every good run in /backups/.last_ok
# (the container's healthcheck goes unhealthy when that marker gets stale).
set -eu

HOST="${DB_HOST:-mysql}"
INTERVAL_HOURS="${BACKUP_INTERVAL_HOURS:-24}"
KEEP_DAYS="${BACKUP_KEEP_DAYS:-14}"
DIR=/backups
# A zero or non-numeric interval would turn this into a busy loop.
case "$INTERVAL_HOURS" in '' | *[!0-9]* | 0) INTERVAL_HOURS=24 ;; esac
export MYSQL_PWD="$DB_PASSWORD" # keeps the password out of the process list

backup_once() {
  name="loopcasts-$(date -u +%Y%m%d-%H%M%S).sql.gz"
  sql="$DIR/$name.sql.partial"
  partial="$DIR/$name.partial"
  # --single-transaction: a consistent snapshot without locking the live site.
  # --no-tablespaces: the app user doesn't have (and doesn't need) the PROCESS privilege.
  # Dump to a plain file first so a mysqldump failure can't hide behind gzip's exit code
  # in a pipe; the result only gets its final name once it is complete and intact.
  if mysqldump -h "$HOST" -u "$DB_USER" --single-transaction --no-tablespaces --routines "$DB_NAME" > "$sql" \
    && tail -n 3 "$sql" | grep -q '^-- Dump completed' \
    && gzip -c "$sql" > "$partial" && gzip -t "$partial"; then
    mv "$partial" "$DIR/$name"
    touch "$DIR/.last_ok"
    echo "[backup] wrote $name ($(wc -c < "$DIR/$name") bytes)"
    status=0
  else
    echo "[backup] FAILED: no backup was written" >&2
    status=1
  fi
  # Whatever happened, don't leave half-written files behind.
  find "$DIR" -name '*.partial' -delete
  if [ "$status" -eq 0 ]; then
    find "$DIR" -name 'loopcasts-*.sql.gz' -mtime +"$KEEP_DAYS" -print -delete | sed 's/^/[backup] removed old /'
  fi
  return "$status"
}

mkdir -p "$DIR"
while true; do
  backup_once || true
  sleep $((INTERVAL_HOURS * 3600))
done
