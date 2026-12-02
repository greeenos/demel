#!/bin/sh
# Copies the server's database backups to this computer. On the server they sit on the same disk as the database,
# so one disk failure would lose both. The backup folder belongs to the container user, so the files are streamed
# out of the container (needs ssh access and docker rights on the server).
#
# Run it by hand or from a scheduler (see README). Settings, all optional:
#   DEMEL_SSH_HOST    ssh name of the server (default: server)
#   DEMEL_BACKUP_DIR  where to keep the copies (default: ~/Backups/demel)
#   DEMEL_BACKUP_KEEP how many files to keep (default: 30)
set -eu
HOST="${DEMEL_SSH_HOST:-server}"
DEST="${DEMEL_BACKUP_DIR:-$HOME/Backups/demel}"
KEEP="${DEMEL_BACKUP_KEEP:-30}"
mkdir -p "$DEST"
chmod 700 "$DEST"
ssh -o BatchMode=yes -o ConnectTimeout=20 "$HOST" "docker exec demel tar -c -C /app/data/backups ." | tar -x -C "$DEST"
newest="$(ls -1t "$DEST"/*.sqlite | head -n 1)"
[ "$(sqlite3 "$newest" 'PRAGMA integrity_check')" = "ok" ] || { echo "Newest backup is damaged: $newest" >&2; exit 1; }
ls -1t "$DEST"/*.sqlite | tail -n +"$((KEEP + 1))" | xargs rm -f
echo "$(date '+%Y-%m-%d %H:%M') ok: $(ls -1 "$DEST"/*.sqlite | wc -l | tr -d ' ') backups in $DEST, newest $(basename "$newest")"
