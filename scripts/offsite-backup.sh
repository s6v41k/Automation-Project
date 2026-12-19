#!/bin/sh
# Runs inside the `offsite` container (compose profile "offsite"): copies the database dumps and the
# uploaded lesson videos to S3-compatible storage, encrypted on this machine first (rclone "crypt":
# file contents and file names), so the storage provider only ever holds ciphertext.
#
#   (no argument)        every OFFSITE_INTERVAL_HOURS: upload, then prove the copy can be restored
#   list                 what is stored (decrypted names)
#   fetch <file>         download one dump into /backups (then: scripts/db-restore.sh backups/<file>)
#   verify               restore the newest dump into a temporary folder and check that it is intact
#
# Dumps are mirrored (a dump deleted locally after BACKUP_KEEP_DAYS leaves the remote too, which keeps the
# retention promised in the Privacy Policy). Videos are only ever added, never deleted remotely.
set -eu

INTERVAL_HOURS="${OFFSITE_INTERVAL_HOURS:-24}"
case "$INTERVAL_HOURS" in '' | *[!0-9]* | 0) INTERVAL_HOURS=24 ;; esac
BUCKET="${OFFSITE_S3_BUCKET:-loopcasts-backups}"

: "${OFFSITE_S3_ACCESS_KEY:?OFFSITE_S3_ACCESS_KEY is required}"
: "${OFFSITE_S3_SECRET_KEY:?OFFSITE_S3_SECRET_KEY is required}"
: "${BACKUP_ENCRYPTION_PASSPHRASE:?BACKUP_ENCRYPTION_PASSPHRASE is required}"

# Two rclone remotes defined by environment variables only (nothing is written to disk):
# "store" is the bucket, "vault" is the encrypting layer on top of it.
export RCLONE_CONFIG_STORE_TYPE=s3
export RCLONE_CONFIG_STORE_PROVIDER="${OFFSITE_S3_PROVIDER:-Other}"
export RCLONE_CONFIG_STORE_ENDPOINT="${OFFSITE_S3_ENDPOINT:-}"
export RCLONE_CONFIG_STORE_ACCESS_KEY_ID="$OFFSITE_S3_ACCESS_KEY"
export RCLONE_CONFIG_STORE_SECRET_ACCESS_KEY="$OFFSITE_S3_SECRET_KEY"
export RCLONE_CONFIG_VAULT_TYPE=crypt
export RCLONE_CONFIG_VAULT_REMOTE="store:$BUCKET"
RCLONE_CONFIG_VAULT_PASSWORD="$(rclone obscure "$BACKUP_ENCRYPTION_PASSPHRASE")"
export RCLONE_CONFIG_VAULT_PASSWORD

newest_dump() { rclone lsf vault:db --files-only 2>/dev/null | sort | tail -n 1; }

verify() {
  # Restore test: fetch the newest dump back through the decryption layer and check it the way a
  # restore would need it (valid gzip, and the dump ran to its end).
  name="$(newest_dump)"
  [ -n "$name" ] || { echo "[offsite] verify FAILED: no dump found (nothing stored yet, or the passphrase is wrong)" >&2; return 1; }
  tmp="$(mktemp -d)"
  if rclone copyto "vault:db/$name" "$tmp/$name" && gzip -t "$tmp/$name" \
    && gunzip -c "$tmp/$name" | tail -n 3 | grep -q '^-- Dump completed'; then
    echo "[offsite] verified: $name restores and is intact ($(wc -c < "$tmp/$name") bytes)"
    rm -rf "$tmp"
    return 0
  fi
  echo "[offsite] verify FAILED for $name" >&2
  rm -rf "$tmp"
  return 1
}

upload_once() {
  rclone mkdir "store:$BUCKET"
  rclone sync /backups vault:db --include 'loopcasts-*.sql.gz' \
    && { [ ! -d /videos ] || rclone copy /videos vault:videos; } \
    && verify \
    && touch /state/.last_ok \
    && echo "[offsite] done"
}

case "${1:-run}" in
  list)
    rclone lsl vault: ;;
  fetch)
    [ -n "${2:-}" ] || { echo "usage: fetch <dump file name>" >&2; exit 1; }
    rclone copyto "vault:db/$2" "/backups/$2" && gzip -t "/backups/$2" && echo "Fetched to backups/$2" ;;
  verify)
    verify ;;
  run)
    mkdir -p /state
    while true; do
      upload_once || echo "[offsite] FAILED: the off-site copy is not up to date" >&2
      sleep $((INTERVAL_HOURS * 3600))
    done ;;
  *)
    echo "unknown command: $1" >&2; exit 1 ;;
esac
