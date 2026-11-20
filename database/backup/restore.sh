#!/usr/bin/env bash
# ---------------------------------------------------------------------
#  Restore smart_tourism from a backup made by backup.sh
#    ./restore.sh dumps/smart_tourism_20261120_023000.sql.gz
#  The dump contains CREATE DATABASE, so the database is recreated.
# ---------------------------------------------------------------------
set -euo pipefail
FILE="${1:?usage: restore.sh <backup.sql.gz>}"
USER="${MYSQL_USER:-root}"
echo "Restoring $FILE ..."
gunzip -c "$FILE" | mysql -u "$USER" ${MYSQL_PWD:+-p"$MYSQL_PWD"}
echo "Restore complete. Verify with:"
echo "  mysql -u $USER -p -e 'SELECT COUNT(*) FROM smart_tourism.hotel_booking;'"
