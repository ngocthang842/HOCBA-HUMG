#!/usr/bin/env bash
set -euo pipefail

BACKUP_DIR="${1:-./backups}"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
mkdir -p "$BACKUP_DIR"

echo "[1/2] Backing up PostgreSQL..."
docker compose -f infra/docker-compose.yml exec -T postgres pg_dump -U "${POSTGRES_USER:-mda_user}" "${POSTGRES_DB:-mda_admission}" | gzip > "$BACKUP_DIR/pg_${TIMESTAMP}.sql.gz"

echo "[2/2] Backing up MinIO bucket..."
docker compose -f infra/docker-compose.yml exec -T minio-init mc mirror --overwrite local/hocba "/tmp/hocba_backup" || true

echo "Backup completed: $BACKUP_DIR/pg_${TIMESTAMP}.sql.gz"
