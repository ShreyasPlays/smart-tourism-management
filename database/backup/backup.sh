#!/usr/bin/env bash
# ---------------------------------------------------------------------
#  Full logical backup of smart_tourism (schema + data + routines +
#  triggers + views) into database/backup/dumps/, keeping the last 7.
#
#    ./backup.sh                    # uses MYSQL_USER / MYSQL_PWD env vars
#    MYSQL_USER=st_admin ./backup.sh
#
#  Schedule daily (Linux):  crontab -e
#    30 2 * * * /path/to/database/backup/backup.sh >> /var/log/st_backup.log 2>&1
# ---------------------------------------------------------------------
set -euo pipefail
DB="${DB_NAME:-smart_tourism}"
USER="${MYSQL_USER:-root}"
DIR="$(cd "$(dirname "$0")" && pwd)/dumps"
STAMP="$(date +%Y%m%d_%H%M%S)"
FILE="$DIR/${DB}_${STAMP}.sql.gz"
mkdir -p "$DIR"

# --single-transaction : consistent snapshot without locking InnoDB tables
# --routines --triggers --events : include stored procedures, functions, triggers
mysqldump -u "$USER" ${MYSQL_PWD:+-p"$MYSQL_PWD"} \
  --single-transaction --routines --triggers --events \
  --set-gtid-purged=OFF --databases "$DB" | gzip > "$FILE"

echo "Backup written: $FILE ($(du -h "$FILE" | cut -f1))"
# keep only the 7 most recent backups
ls -1t "$DIR"/${DB}_*.sql.gz | tail -n +8 | xargs -r rm --
