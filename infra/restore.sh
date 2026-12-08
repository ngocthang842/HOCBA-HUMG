#!/usr/bin/env bash
set -euo pipefail

BACKUP_FILE="${1:?Usage: restore.sh <path/to/pg_backup.sql.gz>}"
echo "Restoring PostgreSQL from $BACKUP_FILE..."
gunzip -c "$BACKUP_FILE" | docker compose -f infra/docker-compose.yml exec -T postgres psql -U "${POSTGRES_USER:-mda_user}" -d "${POSTGRES_DB:-mda_admission}"
echo "Restore completed."
