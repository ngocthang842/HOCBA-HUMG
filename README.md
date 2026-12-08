# Cổng Xét Tuyển Học Bạ THPT – Trường Đại học Mỏ - Địa chất (Mã trường: MDA)

Phần mềm hoàn chỉnh phục vụ xét tuyển học bạ trực tuyến cho **Trường Đại học Mỏ - Địa chất (MDA)** gồm:
- **Cổng công khai & Công cụ tính điểm thử** (45 ngành đào tạo thật, 34 tổ hợp môn, ưu tiên giảm dần mốc 22,5).
- **Cổng thí sinh 5 bước** (tự lưu nháp mỗi 3 giây, hỗ trợ ảnh `JPG/PNG/WebP` & tệp `PDF`, **đối chiếu 2 tầng với ô ảnh cắt mini `<canvas>` ngay cạnh từng ô điểm**, hoàn toàn không chứa thuật ngữ kỹ thuật).
- **Cổng cán bộ 11 phân hệ** (RBAC 5 vai trò + phạm vi theo Khoa/Ngành, duyệt song song `FOR UPDATE SKIP LOCKED` khóa 15 phút, phím tắt `A/R/N`, Trung tâm dữ liệu 7 tab, Mô phỏng lọc ảo & Công bố kết quả, TOTP 2FA, Audit Logs).
- **Trợ lý tuyển sinh & Trợ lý cán bộ** (NLP tiếng Việt, chuẩn hóa viết tắt/không dấu, phân loại 27 ý định, truy vấn SQL chính xác + Hybrid BM25/TF-IDF, nút Huấn luyện lại hot-reload).
- **Plug-in đọc học bạ (`OCRProvider`)**: Đang chạy `MockProvider`, sẵn sàng chuyển sang `PaddleProvider` qua biến môi trường `OCR_PROVIDER=paddle`.

---

## 1. Cấu trúc thư mục

- `/backend`: Python FastAPI + SQLAlchemy 2 (async) + Alembic + PostgreSQL (`pgcrypto`, `unaccent`, `pg_trgm`, Materialized View) + `arq` Worker + `pytest`
- `/frontend`: Next.js 14 (App Router, TypeScript) + Tailwind CSS + Recharts + `vitest`
- `/infra`: `docker-compose.yml`, `docker-compose.prod.yml`, `nginx.conf`, `backup.sh`, `restore.sh`
- `/seed`: `majors_2026.json`, `combinations.json`, `faq_seed.json`
- `/assets`: Logo & Banner kỷ niệm 60 năm Trường Đại học Mỏ - Địa chất
- `/loadtest`: Kịch bản kiểm thử tải `k6_admission.js`
- `/docs`: Báo cáo thiết kế, Bộ prompt & [HUONG_DAN_CAM_MODEL.md](docs/HUONG_DAN_CAM_MODEL.md)

---

## 2. Hướng dẫn cài đặt & chạy dự án (khi mới `git clone` về)

### Bước 1: Clone mã nguồn và tạo file `.env`
```bash
git clone https://github.com/tcong0519/Ph-n-M-m-Qu-n-L-X-t-Tuy-n-HUMG.git
cd Ph-n-M-m-Qu-n-L-X-t-Tuy-n-HUMG
cp .env.example .env   # Trên Windows PowerShell: Copy-Item .env.example .env
```

### Bước 2: Chọn 1 trong 3 cách cấu hình Cơ sở dữ liệu trong `.env`

- **Cách A – Dùng PostgreSQL trên Cloud (Supabase / Neon / Server riêng):**
  Mở `.env` và dán Connection URL vào `DATABASE_URL` & `DATABASE_URL_SYNC`:
  ```env
  DATABASE_URL=postgresql://user:password@host:5432/postgres
  DATABASE_URL_SYNC=postgresql://user:password@host:5432/postgres
  ```
  *(Nếu dùng chung DB Supabase đã khởi tạo sẵn của nhóm thì không cần chạy lại migrate/seed).*

- **Cách B – Chạy trọn bộ bằng Docker Compose (tự dựng PostgreSQL 16 + PgBouncer + Redis + MinIO + Nginx):**
  ```bash
  docker compose -f infra/docker-compose.yml --env-file .env up -d --build
  docker compose -f infra/docker-compose.yml exec backend alembic upgrade head
  docker compose -f infra/docker-compose.yml exec backend python scripts/seed.py
  ```
  Sau đó mở thẳng `http://localhost` (qua Nginx) hoặc `http://localhost:3000`.

- **Cách C – Chạy thử nhanh trên máy cá nhân không có Docker / PostgreSQL:**
  Trong `.env`, đổi `DATABASE_URL` sang SQLite nội bộ:
  ```env
  DATABASE_URL=sqlite+aiosqlite:///./mda_local.db
  DATABASE_URL_SYNC=sqlite:///./mda_local.db
  ```

### Bước 3: Cài thư viện & khởi động (khi chạy trực tiếp không qua Docker)

**Terminal 1 – Backend FastAPI (cổng 8000):**
```powershell
cd backend
pip install -r requirements.txt

# Chỉ cần chạy 2 lệnh dưới nếu dùng DB mới trống (chưa có bảng/dữ liệu):
alembic upgrade head
python scripts/seed.py

# Huấn luyện bộ phân loại ý định Trợ lý tuyển sinh (tạo file .pkl local):
python scripts/augment_faq.py
python scripts/train_intent.py

# Chạy API server:
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

**Terminal 2 – Frontend Next.js (cổng 3000):**
```powershell
cd frontend
npm install
npm run dev
```
Truy cập trình duyệt tại: `http://localhost:3000`

---

## 3. Tài khoản đăng nhập thử nghiệm (5 vai trò RBAC)

Mật khẩu mặc định cho tất cả tài khoản mẫu: **`Mda@2026!`**

| Vai trò | Email đăng nhập | Phạm vi dữ liệu | Đường dẫn sau đăng nhập |
| :--- | :--- | :--- | :--- |
| **Quản trị hệ thống** (`SUPER_ADMIN`) | `admin@mda.edu.vn` | Toàn hệ thống (`ALL:*`) | `/can-bo` |
| **Trưởng ban tuyển sinh** (`ADMISSION_MANAGER`) | `manager@mda.edu.vn` | Toàn trường (`ALL:*`) | `/can-bo` |
| **Cán bộ xét duyệt** (`REVIEWER`) | `reviewer1@mda.edu.vn` | Khoa CNTT (`FACULTY:CNTT`) | `/can-bo/hang-doi` |
| **Cán bộ xét duyệt** (`REVIEWER`) | `reviewer2@mda.edu.vn` | Toàn trường (`ALL:*`) | `/can-bo/hang-doi` |
| **Cán bộ hỗ trợ** (`SUPPORT`) | `support@mda.edu.vn` | Bản che CCCD, ẩn ảnh học bạ | `/can-bo/ho-tro` |
| **Thí sinh** (`CANDIDATE`) | `thisinh@mda.edu.vn` | Hồ sơ cá nhân (`MDA26-000001`) | `/thi-sinh/dang-ky` |

---

## 4. Chạy bộ kiểm thử tự động

```powershell
# Kiểm thử Backend (20 ca tính điểm + RBAC 5 vai trò + 100 lượt nhận duyệt song song + Bảo mật & Từ ngữ giao diện)
cd backend
pytest -v

# Kiểm thử Frontend (20 ca tính điểm đồng nhất 100% với Backend)
cd ../frontend
npm test
```
