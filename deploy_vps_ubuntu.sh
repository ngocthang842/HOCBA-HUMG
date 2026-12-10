#!/usr/bin/env bash
set -e

echo "======================================================================"
echo "  CAI DAT BACKEND + 3 MODEL OCR + 25 ANH THAT LEN VPS UBUNTU (2GB RAM)"
echo "======================================================================"

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$APP_DIR"

# 1. Tao 2GB Swap chong tran RAM tren VPS 2GB (goi 58k)
if [ ! -f /swapfile ] && [ "$(swapon --show | wc -l)" -eq 0 ]; then
  echo "[1/6] Dang tao 2GB Swap tren o NVMe..."
  sudo fallocate -l 2G /swapfile || sudo dd if=/dev/zero of=/swapfile bs=1M count=2048
  sudo chmod 600 /swapfile
  sudo mkswap /swapfile
  sudo swapon /swapfile
  if ! grep -q "/swapfile" /etc/fstab; then
    echo "/swapfile none swap sw 0 0" | sudo tee -a /etc/fstab >/dev/null
  fi
else
  echo "[1/6] Da co Swap, bo qua."
fi

# 2. Cai goi he thong can thiet cho PaddleOCR + OpenCV + Python
echo "[2/6] Dang cai thu vien he thong Ubuntu..."
sudo apt-get update -y
sudo apt-get install -y python3 python3-venv python3-pip libgomp1 libgl1 libglib2.0-0 libpq-dev poppler-utils curl

# 3. Khoi tao .env neu chua co (che do SQLite + PaddleOCR CPU)
if [ ! -f ".env" ]; then
  echo "[3/6] Dang tao .env tu .env.example (SQLite + PaddleOCR CPU)..."
  cp .env.example .env
  sed -i 's/^OCR_DEVICE=.*/OCR_DEVICE=cpu/' .env || true
else
  echo "[3/6] Da co .env, giu nguyen."
fi

# 4. Tao virtualenv & cai backend/requirements.txt
echo "[4/6] Dang cai dat backend/.venv (PaddlePaddle + FastAPI)..."
if [ ! -x "backend/.venv/bin/python" ]; then
  python3 -m venv backend/.venv
fi
backend/.venv/bin/python -m pip install --upgrade pip
backend/.venv/bin/pip install -r backend/requirements.txt

# 5. Nap DB mau (45 nganh + FAQ + 4 vai tro RBAC) + 25 anh hoc ba that
echo "[5/6] Dang khoi tao Database va nap 25 anh hoc ba that..."
(
  cd backend
  .venv/bin/python scripts/seed.py
  .venv/bin/python scripts/deploy_25_test_profiles.py
)

# 6. Tao systemd service chay ngam 24/7 (--workers 1 tiet kiem RAM cho VPS 2GB)
echo "[6/6] Dang cau hinh dich vu chay ngam 24/7 (hocba-backend)..."
SVC_USER="$(whoami)"
sudo tee /etc/systemd/system/hocba-backend.service >/dev/null <<EOF
[Unit]
Description=HOCBA-HUMG FastAPI + PaddleOCR Backend
After=network.target

[Service]
Type=simple
User=$SVC_USER
WorkingDirectory=$APP_DIR/backend
EnvironmentFile=$APP_DIR/.env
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
echo "  -> Link Backend dan vao Vercel (BACKEND_INTERNAL_URL):"
echo "     http://$PUB_IP:8000"
echo "  -> Xem log real-time: sudo journalctl -u hocba-backend -f"
echo "======================================================================"
