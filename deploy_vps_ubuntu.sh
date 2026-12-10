#!/usr/bin/env bash
set -e

echo "======================================================================"
echo "  CAI DAT BACKEND + POSTGRESQL + 3 MODEL OCR LEN VPS UBUNTU (2GB RAM)"
echo "======================================================================"

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$APP_DIR"

# 1. Tao 3GB Swap chong tran RAM tren VPS 2GB (goi 58k, o 25GB NVMe)
if [ ! -f /swapfile ] && [ "$(swapon --show=NAME --noheadings | wc -l)" -eq 0 ]; then
  echo "[1/7] Dang tao 3GB Swap tren o SSD NVMe..."
  sudo fallocate -l 3G /swapfile || sudo dd if=/dev/zero of=/swapfile bs=1M count=3072
  sudo chmod 600 /swapfile
  sudo mkswap /swapfile
  sudo swapon /swapfile
  if ! grep -q "/swapfile" /etc/fstab; then
    echo "/swapfile none swap sw 0 0" | sudo tee -a /etc/fstab >/dev/null
  fi
else
  echo "[1/7] Da co Swap ($(swapon --show=SIZE --noheadings | head -n1)), bo qua."
fi

# 2. Cai goi he thong can thiet + PostgreSQL 14/16 ngay tren VPS
echo "[2/7] Dang cai thu vien he thong Ubuntu & PostgreSQL..."
export DEBIAN_FRONTEND=noninteractive
sudo apt-get update -y
sudo apt-get install -y python3 python3-venv python3-pip libgomp1 libgl1 libglib2.0-0 libpq-dev poppler-utils curl openssl postgresql postgresql-contrib

# 3. Khoi dong va tao Database PostgreSQL noi bo (chi nghe tren 127.0.0.1, ~100MB RAM)
echo "[3/7] Dang khoi tao Database PostgreSQL (mda_admission)..."
sudo systemctl enable postgresql
sudo systemctl start postgresql

DB_PASS="MdaVps2026Postgres"
(
  cd /tmp
  if sudo -u postgres psql -tc "SELECT 1 FROM pg_roles WHERE rolname='mda_user'" | grep -q 1; then
    sudo -u postgres psql -c "ALTER USER mda_user WITH SUPERUSER PASSWORD '$DB_PASS';" >/dev/null
  else
    sudo -u postgres psql -c "CREATE USER mda_user WITH SUPERUSER PASSWORD '$DB_PASS';" >/dev/null
  fi

  if ! sudo -u postgres psql -tc "SELECT 1 FROM pg_database WHERE datname='mda_admission'" | grep -q 1; then
    sudo -u postgres psql -c "CREATE DATABASE mda_admission OWNER mda_user;" >/dev/null
  fi
)

# 4. Khoi tao / cap nhat .env chuan PostgreSQL + PaddleOCR CPU (1 Core / 2 Threads)
echo "[4/7] Dang cau hinh .env ket noi PostgreSQL noi bo & PaddleOCR CPU..."
if [ ! -f ".env" ]; then
  cp .env.example .env
fi
RAND_SECRET="$(openssl rand -hex 24 2>/dev/null || date +%s%N)"
sed -i "s|^DATABASE_URL=.*|DATABASE_URL=postgresql+asyncpg://mda_user:${DB_PASS}@127.0.0.1:5432/mda_admission|" .env
sed -i "s|^DATABASE_URL_SYNC=.*|DATABASE_URL_SYNC=postgresql://mda_user:${DB_PASS}@127.0.0.1:5432/mda_admission|" .env
sed -i "s|^OCR_PROVIDER=.*|OCR_PROVIDER=paddle|" .env
sed -i "s|^OCR_DEVICE=.*|OCR_DEVICE=cpu|" .env
if grep -q "^SECRET_KEY=mda-dev-" .env; then
  sed -i "s|^SECRET_KEY=.*|SECRET_KEY=${RAND_SECRET}|" .env
fi
if ! grep -q "^OCR_CPU_THREADS=" .env; then
  echo "OCR_CPU_THREADS=2" >> .env
fi

# 5. Tao virtualenv & cai backend/requirements.txt
echo "[5/7] Dang cai dat backend/.venv (PaddlePaddle + FastAPI + asyncpg)..."
if [ ! -x "backend/.venv/bin/python" ]; then
  python3 -m venv backend/.venv
fi
backend/.venv/bin/python -m pip install --upgrade pip
backend/.venv/bin/pip install --no-cache-dir -r backend/requirements.txt

# 6. Nap DB mau PostgreSQL (45 nganh + FAQ + 4 vai tro RBAC + pg_trgm + Materialized View) + 25 anh that
echo "[6/7] Dang nap PostgreSQL (45 nganh + FAQ + 25 anh hoc ba that - khoang 1-2 phut)..."
(
  cd backend
  OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 .venv/bin/python scripts/seed.py
  OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 .venv/bin/python scripts/deploy_25_test_profiles.py
)

# 7. Tao systemd service chay ngam 24/7 (--workers 1 + OMP_NUM_THREADS=1)
echo "[7/7] Dang cau hinh dich vu chay ngam 24/7 (hocba-backend)..."
SVC_USER="$(whoami)"
sudo tee /etc/systemd/system/hocba-backend.service >/dev/null <<EOF
[Unit]
Description=HOCBA-HUMG FastAPI + PostgreSQL + PaddleOCR Backend
After=network.target postgresql.service
Requires=postgresql.service

[Service]
Type=simple
User=$SVC_USER
WorkingDirectory=$APP_DIR/backend
EnvironmentFile=$APP_DIR/.env
Environment="OMP_NUM_THREADS=1"
Environment="MKL_NUM_THREADS=1"
Environment="OCR_CPU_THREADS=2"
ExecStart=$APP_DIR/backend/.venv/bin/python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 1
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable hocba-backend
sudo systemctl restart hocba-backend

# Mo cong 8000 neu VPS co bat tuong lua UFW
if command -v ufw >/dev/null 2>&1 && sudo ufw status | grep -q "Status: active"; then
  sudo ufw allow 8000/tcp || true
fi

sleep 4
PUB_IP=$(curl -s --max-time 4 ifconfig.me || hostname -I | awk '{print $1}')
echo ""
echo "======================================================================"
echo "  CAI DAT HOAN TAT! Dang kiem tra /health..."
curl -s http://127.0.0.1:8000/health || true
echo ""
echo "  -> Link Backend VPS cua ban: http://$PUB_IP:8000"
echo "  -> Xem log real-time: sudo journalctl -u hocba-backend -f"
echo "======================================================================"
