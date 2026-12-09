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

## 3. Tài khoản đăng nhập thử nghiệm & Phân quyền RBAC (4 vai trò)

Mật khẩu mặc định cho tất cả tài khoản mẫu: **`Mda@2026!`**

| Vai trò | Email đăng nhập | Phạm vi dữ liệu | Đường dẫn sau đăng nhập |
| :--- | :--- | :--- | :--- |
| **Quản trị hệ thống** (`SUPER_ADMIN`) | `admin@mda.edu.vn` | Toàn hệ thống (`ALL:*`) | `/can-bo` |
| **Cán bộ xét duyệt** (`REVIEWER`) | `reviewer1@mda.edu.vn` | Khoa CNTT (`FACULTY:CNTT`) | `/can-bo/hang-doi` |
| **Cán bộ xét duyệt** (`REVIEWER`) | `reviewer2@mda.edu.vn` | Toàn trường (`ALL:*`) | `/can-bo/hang-doi` |
| **Cán bộ hỗ trợ** (`SUPPORT`) | `support@mda.edu.vn` | Bản che CCCD, ẩn ảnh học bạ | `/can-bo/ho-tro` |
| **Thí sinh** (`CANDIDATE`) | `thisinh@mda.edu.vn` | Hồ sơ cá nhân (`MDA26-000001`) | `/thi-sinh/dang-ky` |

### 3.1. Tóm tắt quyền hạn & Menu hiển thị theo từng vai trò

> **Mô hình 4 vai trò gọn nhẹ**: `SUPER_ADMIN` nắm toàn quyền quản trị hệ thống và điều hành tuyển sinh; `REVIEWER` tập trung kiểm tra, đối chiếu học bạ và duyệt hồ sơ; `SUPPORT` xử lý hỗ trợ thí sinh; `CANDIDATE` nộp hồ sơ và xem kết quả.

| Vai trò | Menu nhìn thấy | Quyền chi tiết |
| :--- | :--- | :--- |
| **`SUPER_ADMIN`** *(Quản trị hệ thống)* | **11/11 mục** | Toàn bộ **22 quyền**: mọi quyền nghiệp vụ (xem hồ sơ & ảnh học bạ, từ chối chính thức `review_reject`, đặt chỉ tiêu & điểm chuẩn `manage_quotas_benchmarks`, khóa & công bố kết quả `publish_admission`, phân công `manage_assignments`, phát thông báo hàng loạt `send_notifications`, duyệt FAQ `manage_faq_approve`, nhập/xuất dữ liệu `import_export_data`, `manage_data_center`, xem toàn bộ audit log `view_audit_logs`) + quyền hệ thống (`manage_users`, `manage_staff_l2_l3`, `manage_system_config`, `backup_restore`). |
| **`REVIEWER`** *(Cán bộ duyệt)* | **5 mục**: `1. Tổng quan`, `2. Hàng đợi duyệt`, `3. Tất cả hồ sơ`, `9. Trợ lý cán bộ`, `11. Nhật ký & cấu hình` | **6 quyền**: xem hồ sơ & ảnh học bạ gốc (`view_profiles`, `view_transcript_image`), duyệt đạt hoặc yêu cầu bổ sung (`review_approve_update`), **chỉ được đề xuất từ chối** (`review_propose_reject`), xem thống kê (`view_analytics`), xem log của chính mình (`view_own_audit_logs`). |
| **`SUPPORT`** *(Cán bộ hỗ trợ)* | **6 mục**: `1. Tổng quan`, `3. Tất cả hồ sơ`, `7. Thông báo`, `8. Hỗ trợ & Kho tri thức`, `9. Trợ lý cán bộ`, `11. Nhật ký & cấu hình` | **8 quyền**: xem hồ sơ ở chế độ **che thông tin nhạy cảm** (`view_masked_profiles`, không xem ảnh học bạ & không duyệt), xử lý ticket (`manage_tickets`), xem log chat (`view_chat_logs`), đề xuất FAQ (`manage_faq_propose`), soạn nháp thông báo (`draft_notifications`), xem thống kê & log của mình. |
| **`CANDIDATE`** *(Thí sinh)* | Không vào `/can-bo` | **1 quyền** (`manage_own_profile`): tự tạo/sửa/nộp hồ sơ của chính mình, xem kết quả và tải giấy báo trúng tuyển. |

### 3.2. Bảng chức năng chi tiết 25 quyền (`backend/app/core/rbac.py`)

#### Nhóm Hồ sơ & Duyệt học bạ
| Mã quyền | Chức năng chi tiết | Vai trò sở hữu |
| :--- | :--- | :--- |
| `view_profiles` | Xem danh sách và thông tin hồ sơ thí sinh | `SUPER_ADMIN`, `REVIEWER`, `SUPPORT` |
| `view_masked_profiles` | Xem hồ sơ ở chế độ che dữ liệu nhạy cảm (CCCD/SĐT/Email) | `SUPPORT` |
| `view_transcript_image` | Xem ảnh scan/chụp học bạ gốc của thí sinh | `SUPER_ADMIN`, `REVIEWER` |
| `review_approve_update` | Duyệt đạt hồ sơ (`APPROVED`) hoặc yêu cầu bổ sung (`NEED_UPDATE`) | `SUPER_ADMIN`, `REVIEWER` |
| `review_propose_reject` | Đề xuất từ chối hồ sơ (chuyển cấp trên xem xét, chưa kết thúc hẳn) | `SUPER_ADMIN`, `REVIEWER` |
| `review_reject` | Ra quyết định từ chối hồ sơ chính thức (`REJECTED`) | `SUPER_ADMIN` |
| `manage_assignments` | Phân công, điều phối hồ sơ cho các cán bộ duyệt | `SUPER_ADMIN` |

#### Nhóm Xét tuyển, Điểm chuẩn & Dữ liệu
| Mã quyền | Chức năng chi tiết | Vai trò sở hữu |
| :--- | :--- | :--- |
| `manage_quotas_benchmarks` | Thiết lập, chỉnh sửa chỉ tiêu ngành và điểm chuẩn dự kiến | `SUPER_ADMIN` |
| `publish_admission` | Chạy lọc ảo, khóa đợt xét tuyển và công bố kết quả trúng tuyển | `SUPER_ADMIN` |
| `import_export_data` | Nhập/xuất dữ liệu danh sách hồ sơ, kết quả (Excel/CSV) | `SUPER_ADMIN` |
| `manage_data_center` | Quản lý danh mục ngành, tổ hợp, đợt tuyển sinh tại Trung tâm dữ liệu | `SUPER_ADMIN` |
| `backup_restore` | Tạo bản sao lưu và khôi phục dữ liệu hệ thống | `SUPER_ADMIN` |

#### Nhóm Thông báo, Hỗ trợ & Kho tri thức
| Mã quyền | Chức năng chi tiết | Vai trò sở hữu |
| :--- | :--- | :--- |
| `draft_notifications` | Soạn thảo, chuẩn bị nội dung thông báo | `SUPER_ADMIN`, `SUPPORT` |
| `send_notifications` | Phát gửi thông báo (Email/SMS) hàng loạt theo bộ lọc hồ sơ | `SUPER_ADMIN` |
| `manage_tickets` | Tiếp nhận, phản hồi và đóng ticket hỗ trợ của thí sinh | `SUPER_ADMIN`, `SUPPORT` |
| `view_chat_logs` | Xem lịch sử hội thoại của thí sinh với Trợ lý AI | `SUPER_ADMIN`, `SUPPORT` |
| `manage_faq_propose` | Đề xuất thêm/sửa câu hỏi thường gặp (FAQ) vào kho tri thức | `SUPER_ADMIN`, `SUPPORT` |
| `manage_faq_approve` | Phê duyệt và xuất bản FAQ lên hệ thống công khai / chatbot | `SUPER_ADMIN` |

#### Nhóm Quản trị, Thống kê & Nhật ký
| Mã quyền | Chức năng chi tiết | Vai trò sở hữu |
| :--- | :--- | :--- |
| `view_analytics` | Xem dashboard thống kê tổng quan, tiến độ duyệt, phân bố điểm | `SUPER_ADMIN`, `REVIEWER`, `SUPPORT` |
| `view_audit_logs` | Xem toàn bộ nhật ký thao tác (Audit Log) của mọi người dùng | `SUPER_ADMIN` |
| `view_own_audit_logs` | Chỉ xem nhật ký thao tác của chính tài khoản mình | `REVIEWER`, `SUPPORT` |
| `manage_staff_l2_l3` | Tạo/khóa/phân quyền cán bộ cấp duyệt (`REVIEWER`) và hỗ trợ (`SUPPORT`) | `SUPER_ADMIN` |
| `manage_users` | Quản lý toàn bộ tài khoản người dùng ở mọi cấp | `SUPER_ADMIN` |
| `manage_system_config` | Thay đổi cấu hình vận hành hệ thống | `SUPER_ADMIN` |

#### Nhóm Thí sinh
| Mã quyền | Chức năng chi tiết | Vai trò sở hữu |
| :--- | :--- | :--- |
| `manage_own_profile` | Tạo, sửa, upload học bạ, nộp hồ sơ của chính mình, xem kết quả và tải giấy báo trúng tuyển | `CANDIDATE` |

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
