# Báo cáo thiết kế: Cổng xét tuyển học bạ – Trường Đại học Mỏ - Địa chất (MDA)

> **Phạm vi:** Phần mềm hoàn chỉnh (cổng thí sinh, cổng cán bộ, trợ lý hỏi đáp) dựng **trước** khi model OCR train xong. Lớp đọc học bạ được thiết kế dạng **plug-in**: hiện chạy `MockProvider`, train xong chỉ cần đổi biến môi trường `OCR_PROVIDER=paddle` và trỏ đường dẫn model.
>
> **Dữ liệu đi kèm:** [majors_2026.json](../seed/majors_2026.json) (45 ngành, tổ hợp, điểm chuẩn), [combinations.json](../seed/combinations.json) (tổ hợp → môn, ưu tiên), [faq_seed.json](../seed/faq_seed.json) (câu hỏi thường gặp), logo trong [assets](../assets).
>
> **Prompt dựng phần mềm:** [PROMPT_VIBE_CODE.md](PROMPT_VIBE_CODE.md)

---

## 1. Những gì thay đổi so với bản mẫu cũ (HUIT)

| Hạng mục | Bản cũ | Bản mới |
| :--- | :--- | :--- |
| Trường | HUMG | **Trường Đại học Mỏ - Địa chất**, mã **MDA**, khẩu hiệu *"Đoàn kết - Liêm chính - Trách nhiệm - Sáng tạo - Chất lượng"*, logo 60 năm (1966–2026) |
| Màu chủ đạo | `#0054A6` | Xanh dương logo MDA `#1E4FA3` (chính), `#0B2E6B` (đậm), cam nhấn `#F08A24` (dải quỹ đạo trên logo) |
| Ngành / tổ hợp | 6 ngành mẫu | **45 ngành thật**, tổ hợp và điểm chuẩn học bạ 2026 từ dữ liệu bạn cung cấp |
| Công thức | Tổng TB 3 năm | Giữ nguyên: `ĐTB môn = (CN10 + CN11 + CN12)/3`; `ĐXT = Σ 3 môn + ưu tiên` (ưu tiên giảm dần khi ≥ 22,5) |
| Điều kiện | Không có | Tổng 3 môn ≥ **18,00** và hạnh kiểm **Khá** trở lên → hệ thống chặn/cảnh báo ngay khi tính |
| Giao diện thí sinh | Có chữ "AI OCR", "PicoDet", "bounding box", "PostgreSQL" | **Bỏ hết thuật ngữ kỹ thuật.** Chỉ dùng ngôn ngữ thao tác bình thường: *"Tải ảnh học bạ"*, *"Hệ thống đã tự điền điểm, bạn vui lòng kiểm tra lại"* |
| Phân quyền | Thí sinh / Admin | Thí sinh + **4 cấp cán bộ** (mục 4) |
| Admin | 2 mục | **11 mục**, có **Trung tâm dữ liệu** (mục 5) |

### Quy tắc ngôn ngữ ở giao diện thí sinh (bắt buộc)

| Không dùng | Dùng thay |
| :--- | :--- |
| OCR, AI, mô hình, PicoDet, PaddleOCR | *(không nhắc tới)* |
| Bounding box, khung nhận diện | Vùng được đánh dấu trên ảnh |
| Độ tin cậy 0.76 | Ô có viền vàng: *"Vui lòng kiểm tra lại ô này"* |
| Cảnh báo NAME_MISMATCH | *"Họ tên trên học bạ chưa khớp với họ tên bạn khai báo"* |
| PostgreSQL, RAG, BM25 | *(không nhắc tới)* |
| Trợ lý Hybrid RAG | **Trợ lý tuyển sinh** |

> Thuật ngữ kỹ thuật chỉ xuất hiện ở cổng cán bộ (và chỉ ở mức cần thiết để làm việc: độ tin cậy, loại cảnh báo).

---

## 2. Luồng thí sinh (bám theo hướng dẫn của trường)

```mermaid
flowchart LR
    A["Đăng nhập / Đăng ký<br/>Google · Email · SĐT"] --> B["1. Thông tin cá nhân"]
    B --> C["2. Học bạ<br/>Tải ảnh lớp 10 · 11 · 12<br/>Hệ thống tự điền điểm"]
    C --> D["3. Chọn ngành & tổ hợp<br/>Tự tính điểm · So điểm chuẩn"]
    D --> E["4. Minh chứng ưu tiên<br/>(nếu có)"]
    E --> F["5. Xem lại & Cam kết<br/>Nộp hồ sơ"]
    F --> G["Hồ sơ của tôi<br/>Theo dõi 4 bước"]
    G --> H["Nhắc: Đăng ký NV<br/>trên Cổng Bộ GD&ĐT<br/>mã trường MDA"]
```

### Chi tiết từng màn

1. **Trang chủ (công khai):** banner logo 60 năm, thời gian đợt tuyển sinh, nút *Đăng ký xét tuyển*, *Tra cứu điểm chuẩn* (bảng 45 ngành có ô tìm *"Nhập tên/mã ngành bạn muốn tìm kiếm"*), *Hướng dẫn đăng ký*, *Công cụ tính điểm thử* (không cần đăng nhập).
2. **Đăng nhập/đăng ký:** Google OAuth; email + mật khẩu; SĐT + OTP. Quên mật khẩu bằng OTP.
3. **Bước 1 – Thông tin cá nhân:** họ tên, ngày sinh, giới tính, CCCD, dân tộc, SĐT thí sinh/phụ huynh, email, địa chỉ thường trú (tỉnh → xã theo danh mục 2 cấp mới), trường THPT lớp 10/11/12 (chọn từ danh mục `high_schools` → **tự động suy ra Khu vực ưu tiên**), **đối tượng ưu tiên**, năm tốt nghiệp, **hạnh kiểm 3 năm**.
4. **Bước 2 – Học bạ (Đối chiếu 2 tầng cực dễ):** 3 thẻ *Lớp 10 / Lớp 11 / Lớp 12* (hỗ trợ cả ảnh `JPG/PNG/WebP` lẫn tệp **`PDF`**). Tải lên → spinner *"Đang đọc học bạ…"* (2–5 giây) → bảng điểm cả năm tự điền.
   - **Tầng 1 (Đối chiếu ngay trong từng ô):** Ngay bên cạnh mỗi ô nhập điểm `CN` (và ngay cạnh dòng xác nhận Họ tên / Lớp) có **một ô ảnh cắt nhỏ gốc từ học bạ** (ví dụ `[ảnh cắt: 9.1] | [9.1]`). Thí sinh chỉ cần liếc mắt ngay tại chỗ để kiểm tra số máy đọc với nét chữ gốc mà không phải đảo mắt tìm trên cả tờ học bạ lớn.
   - **Tầng 2 (Đối chiếu toàn trang):** Bên trái là ảnh học bạ đầy đủ; khi bấm vào ô điểm hoặc ảnh cắt nhỏ bên phải, ảnh lớn bên trái tự phóng tới đúng dòng môn đó.
   - Ô cần kiểm tra (độ tin cậy thấp hoặc lệch công thức `(HK1 + 2×HK2)/3 ≠ CN`) tự tô viền vàng kèm nhắc *"Vui lòng kiểm tra lại ô này"*; ô đã sửa có biểu tượng bút chì. Nếu ảnh tải lên nhầm khối lớp (`lop`) hoặc lệch `ho_ten`, hệ thống báo nhắc ngay lập tức sau 3 giây. Có nút *Nhập tay* nếu muốn tự nhập (vẫn bắt buộc tải ảnh khi nộp).
5. **Bước 3 – Ngành & tổ hợp:** 
   - Bảng *"Điểm các tổ hợp của bạn"* (tất cả tổ hợp tính được từ môn đã có).
   - Chọn NV1, NV2… (combobox có tìm kiếm theo tên/mã ngành) → tổ hợp chỉ hiện tổ hợp của ngành đó, **mặc định chọn tổ hợp có điểm cao nhất**.
   - Mỗi nguyện vọng hiển thị: *Điểm 3 môn · Ưu tiên · Tổng · Điểm chuẩn tham khảo · Nhãn* `Cao` (≥ chuẩn + 1) / `Khá` (± 1) / `Thấp` (< chuẩn − 1) / `Chưa đủ điều kiện` (< 18).
   - Gợi ý *"5 ngành phù hợp với điểm của bạn"* (lọc ngành có tổ hợp tính được và tổng ≥ điểm chuẩn).
6. **Bước 4 – Minh chứng ưu tiên:** tải file chứng nhận đối tượng/khu vực (không bắt buộc).
7. **Bước 5 – Xem lại & nộp:** tóm tắt toàn bộ, tick cam đoan, Captcha (Cloudflare Turnstile), nộp → cấp **mã hồ sơ `MDA26-000123`** → email xác nhận.
8. **Hồ sơ của tôi:** stepper *Đã nộp → Đang duyệt → Kết quả sơ tuyển → Xác nhận nhập học*; ghi chú của cán bộ (nếu yêu cầu bổ sung); nút *Cập nhật hồ sơ*, *Tải phiếu đăng ký (PDF)*; khung nhắc đăng ký nguyện vọng trên Cổng Bộ.
9. **Trợ lý tuyển sinh:** nút nổi góc phải dưới trên mọi trang thí sinh.

---

## 3. Kiến trúc chịu tải lớn

```mermaid
flowchart TB
    U["Thí sinh / Cán bộ"] --> CDN["CDN + Cloudflare<br/>(WAF, Turnstile, rate limit)"]
    CDN --> FE["Next.js (SSR + static)<br/>N bản"]
    CDN --> NG["Nginx / Load balancer"]
    NG --> API["FastAPI (stateless)<br/>N bản · Gunicorn+Uvicorn"]
    API --> PGB["PgBouncer"] --> PG[("PostgreSQL 16<br/>Primary + Read replica")]
    API --> RD[("Redis<br/>cache · session · queue · rate limit")]
    API -->|presigned URL| S3[("MinIO / S3<br/>ảnh học bạ")]
    U -.->|upload trực tiếp| S3
    API -->|enqueue job| RD
    RD --> W["OCR Worker (GPU/CPU)<br/>Celery / arq · scale độc lập"]
    W --> S3
    W --> PG
    API --> CHAT["Chat service<br/>(Local retriever + Gemini)"]
    W -.->|SSE / WebSocket| U
```

### Các quyết định quan trọng để chịu được hàng chục nghìn thí sinh

| Vấn đề | Giải pháp |
| :--- | :--- |
| Đọc học bạ tốn GPU, chậm | **Không xử lý trong request.** API tạo `ocr_job` → đẩy vào hàng đợi Redis → worker xử lý → báo kết quả qua SSE (hoặc client polling 1,5s). Thêm worker khi tải tăng. |
| Upload ảnh nặng làm nghẽn API | Trình duyệt **upload thẳng lên MinIO/S3 bằng presigned URL** qua Nginx `/storage/` (`MINIO_PUBLIC_ENDPOINT`, không dùng hostname nội bộ `minio:9000`); API chỉ nhận `object_key`. Nén ảnh phía client (≤ 2500px, JPEG 85%). |
| Giờ cao điểm cuối hạn | API stateless chạy nhiều bản; PgBouncer giới hạn kết nối; Redis cache danh mục ngành/tổ hợp (gần như không đổi); rate limit theo IP và tài khoản. |
| Nhiều cán bộ duyệt cùng lúc bị trùng | Hàng đợi duyệt lấy hồ sơ bằng `SELECT … FOR UPDATE SKIP LOCKED` + **khóa hồ sơ (claim) 15 phút**, tự nhả khi hết hạn. |
| Thống kê dashboard nặng | Đọc từ **read replica** + materialized view làm mới mỗi 1–5 phút. |
| Tìm kiếm tên tiếng Việt | Extension `unaccent` + `pg_trgm`, index GIN trên họ tên đã bỏ dấu. |
| Chống spam đăng ký | Turnstile, OTP giới hạn 5 lần/giờ, 1 CCCD = 1 hồ sơ/đợt (unique index). |
| An toàn dữ liệu | HTTPS, JWT ngắn hạn + refresh token, mã hóa cột CCCD/SĐT (pgcrypto), ảnh chỉ xem qua URL ký có hạn 5 phút, audit log mọi lần xem hồ sơ. |
| Kiểm thử tải | k6/Locust: mục tiêu 2.000 người dùng đồng thời, p95 API < 300ms, OCR job p95 < 8s với 4 worker. |

---

## 4. Phân quyền: 1 thí sinh + 4 cấp cán bộ

Đúng như bạn nghĩ: mùa cao điểm cần **nhiều người cùng duyệt**. Đề xuất mô hình RBAC phân cấp:

| Cấp | Mã vai trò | Tên hiển thị | Ai dùng | Quyền chính |
| :---: | :--- | :--- | :--- | :--- |
| 0 | `SUPER_ADMIN` | Quản trị hệ thống | 1–2 người (IT) | Toàn quyền: người dùng, phân quyền, cấu hình, sao lưu, phiên bản model, nhật ký hệ thống |
| 1 | `ADMISSION_MANAGER` | Trưởng ban tuyển sinh | Lãnh đạo Phòng Đào tạo | Quản lý đợt tuyển sinh, chỉ tiêu, điểm chuẩn, **phê duyệt cuối / chốt danh sách**, phân công cán bộ, xem toàn bộ thống kê, xuất dữ liệu |
| 2 | `REVIEWER` | Cán bộ xét duyệt | Chuyên viên, giảng viên được huy động (10–50 người) | Nhận hồ sơ theo **hàng đợi được phân công**, đối soát, Duyệt / Yêu cầu bổ sung / Đề xuất từ chối (từ chối cần cấp 1 xác nhận). **Không** sửa điểm chuẩn, **không** xuất toàn bộ dữ liệu |
| 3 | `SUPPORT` | Cán bộ hỗ trợ (hậu cần) | Tư vấn viên, sinh viên tình nguyện | Xem thông tin liên hệ + trạng thái hồ sơ (che CCCD), trả lời phiếu hỗ trợ, xem lịch sử chat, quản lý FAQ (đề xuất, cấp 1 duyệt). **Không** xem ảnh học bạ, **không** duyệt |
| – | `CANDIDATE` | Thí sinh | — | Chỉ hồ sơ của chính mình |

**Cách cài:** bảng `roles`, `permissions`, `role_permissions`, `user_roles` + **phạm vi dữ liệu** (`user_scopes`: theo ngành, theo khoa, theo đợt). Ví dụ cán bộ Khoa CNTT chỉ thấy hồ sơ có NV vào ngành 7480201, 7460108, 7480201TL. Backend kiểm tra quyền bằng decorator `@require(permission, scope)`; mọi thao tác ghi vào `audit_logs`.

**Ma trận quyền rút gọn:**

| Quyền | SUPER_ADMIN | MANAGER | REVIEWER | SUPPORT |
| :--- | :-: | :-: | :-: | :-: |
| Xem ảnh học bạ | ✓ | ✓ | ✓ (trong phạm vi) | – |
| Duyệt / Yêu cầu bổ sung | ✓ | ✓ | ✓ | – |
| Từ chối hồ sơ | ✓ | ✓ | Đề xuất | – |
| Chỉnh điểm chuẩn, chỉ tiêu | ✓ | ✓ | – | – |
| Chốt danh sách trúng tuyển | ✓ | ✓ | – | – |
| Import/Export dữ liệu | ✓ | ✓ | – | – |
| Quản lý FAQ trợ lý | ✓ | ✓ (duyệt) | – | Đề xuất |
| Quản lý người dùng & phân quyền | ✓ | Cán bộ cấp 2–3 | – | – |
| Cấu hình hệ thống, model | ✓ | – | – | – |
| Xem nhật ký thao tác | ✓ | ✓ | Của mình | Của mình |

---

## 5. Cổng cán bộ: 11 mục (có Trung tâm dữ liệu)

| # | Mục | Nội dung | Vai trò thấy |
| :-: | :--- | :--- | :--- |
| 1 | **Tổng quan** | KPI theo đợt (tổng hồ sơ, đã duyệt, chờ, bổ sung, từ chối), biểu đồ hồ sơ theo ngày, top ngành NV1, tiến độ từng cán bộ, cảnh báo đỏ/vàng | Tất cả cán bộ (theo phạm vi) |
| 2 | **Hàng đợi duyệt** | Danh sách hồ sơ được giao, sắp theo mức rủi ro; nút *Nhận hồ sơ tiếp theo*; màn đối soát ảnh ↔ điểm; phím tắt A (duyệt) / R (bổ sung) / N (tiếp) | MANAGER, REVIEWER |
| 3 | **Tất cả hồ sơ** | Tìm theo mã/CCCD/tên/SĐT, lọc theo ngành, đợt, trạng thái, loại cảnh báo; xem chi tiết; lịch sử thay đổi | MANAGER, REVIEWER (phạm vi), SUPPORT (bản che) |
| 4 | **Phân công** | Tạo nhóm cán bộ, gán theo ngành/khoa; chia tự động (round-robin theo tải hiện tại); đặt SLA (ví dụ 48h); thu hồi/chuyển hồ sơ | MANAGER |
| 5 | **Xét tuyển & điểm chuẩn** | Nhập chỉ tiêu từng ngành; **xét tuyển theo điểm từ cao xuống** (đủ điều kiện, sắp theo điểm và thứ tự NV) → khóa & công bố kết quả sơ tuyển (cập nhật sang Bước 3/4 ở trang *Hồ sơ của tôi* + gửi email) | MANAGER |
| 6 | **Trung tâm dữ liệu** | Xem chi tiết bên dưới (gồm xuất tập **ô bị sửa tay** để train lại OCR & theo dõi **Tỷ lệ sửa tay %**) | SUPER_ADMIN, MANAGER |
| 7 | **Thông báo** | Mẫu email/SMS, gửi hàng loạt theo bộ lọc (ví dụ tất cả hồ sơ *Yêu cầu bổ sung*), lịch sử gửi | MANAGER, SUPPORT (soạn nháp) |
| 8 | **Hỗ trợ & Kho tri thức** | Tab 1: Phiếu hỗ trợ (ticket) từ thí sinh & lịch sử chat; Tab 2: **Kho tri thức (FAQ)** (CRUD câu hỏi/hướng dẫn, đánh dấu `[CẦN XÁC NHẬN]`, nút Huấn luyện lại) | SUPPORT (đề xuất), MANAGER (duyệt) |
| 9 | **Trợ lý cán bộ** | Chat hỏi số liệu tiếng Việt tự nhiên (chế độ nhanh / chế độ AI nâng cao để soạn thông báo) kèm hộp dữ liệu đối chiếu | Tất cả cán bộ (theo phạm vi) |
| 10 | **Người dùng & phân quyền** | Tạo tài khoản cán bộ, gán vai trò + phạm vi, khóa tài khoản, bắt buộc 2FA cho cấp 0–1 | SUPER_ADMIN, MANAGER (cấp 2–3) |
| 11 | **Nhật ký & cấu hình** | Audit log (ai xem/sửa gì, lúc nào, IP); cấu hình đợt tuyển sinh, ngưỡng cảnh báo, phiên bản model đọc học bạ, bật/tắt AI nâng cao | SUPER_ADMIN (MANAGER xem log) |

### Mục 6 – Trung tâm dữ liệu (chi tiết)

| Tab | Chức năng |
| :--- | :--- |
| **Danh mục** | CRUD ngành (mã, tên, tổ hợp, chỉ tiêu, điểm chuẩn tham khảo, khoa), tổ hợp môn, môn học, khu vực/đối tượng ưu tiên, trường THPT, tỉnh/xã. **Import/Export Excel** (dùng file mẫu), có lịch sử phiên bản (năm 2025, 2026…) |
| **Đợt tuyển sinh** | Tạo đợt (Đợt 1, bổ sung…), thời gian mở/đóng, phương thức áp dụng, khóa chỉnh sửa khi hết hạn |
| **Dữ liệu thí sinh** | Bảng tổng hợp toàn bộ hồ sơ, xuất Excel/CSV theo bộ lọc (định dạng chuẩn để đẩy lên hệ thống Bộ), xuất ZIP ảnh học bạ theo ngành |
| **Chất lượng dữ liệu** | Phát hiện: trùng CCCD, trùng ảnh, SĐT/email sai định dạng, điểm ngoài 0–10, hồ sơ treo quá SLA; nút sửa/gộp |
| **Kho ảnh** | Dung lượng, số ảnh, ảnh mồ côi (không gắn hồ sơ) → dọn dẹp |
| **Dữ liệu đọc học bạ** | Các ô cán bộ đã sửa so với giá trị máy đọc → **xuất thành tập dữ liệu bổ sung để train lại model** (vòng lặp cải thiện liên tục) |
| **Sao lưu & lưu trữ** | Lịch backup PostgreSQL (pg_dump hằng ngày + WAL), backup MinIO; lưu trữ dữ liệu năm cũ; ẩn danh hóa dữ liệu khi hết thời hạn lưu |

---

## 6. Cảnh báo tự động (giữ nguyên logic, đổi lời hiển thị)

| Mã | Mức | Điều kiện | Lời hiển thị cho cán bộ | Lời cho thí sinh (nếu bị yêu cầu bổ sung) |
| :--- | :-: | :--- | :--- | :--- |
| `NAME_MISMATCH` | Đỏ | Độ giống họ tên < 85% | Họ tên trên học bạ lớp X: "…" (giống 32%) | Họ tên trên học bạ chưa khớp với họ tên khai báo |
| `GRADE_MISMATCH` | Đỏ | Lớp đọc được ≠ ô tải lên | Ô lớp 10 nhưng học bạ ghi "11A5" | Ảnh tải lên ô lớp 10 có vẻ là học bạ lớp khác |
| `DUPLICATE_IMAGE` | Đỏ | Trùng pHash trong hồ sơ hoặc với hồ sơ khác | Ảnh trùng với hồ sơ MDA26-00xxxx | Ảnh học bạ bị trùng, vui lòng tải đúng ảnh từng lớp |
| `SCORE_EDITED` | Vàng | Điểm xác nhận ≠ điểm máy đọc | Toán 12: máy đọc 6,5 → thí sinh sửa 8,5 | — |
| `FORMULA_ANOMALY` | Vàng | `(HK1 + 2×HK2)/3` lệch CN > 0,2 | Điểm CN lệch công thức | — |
| `LOW_CONFIDENCE` | Vàng | Độ tin cậy < 0,8 | Ảnh mờ tại dòng … | Ảnh chưa rõ, vui lòng chụp lại |
| `NOT_ELIGIBLE` | Vàng | Tổng 3 môn < 18 hoặc hạnh kiểm < Khá | Chưa đạt điều kiện | Chưa đạt điều kiện nộp với tổ hợp này |

---

## 7. Hợp đồng plug-in đọc học bạ & Tối ưu 6 lớp OCR (train xong là cắm vào)

### 7.1. Chuẩn dữ liệu đầu ra (`OCRProvider`)

```python
# backend/app/ocr/base.py
class TranscriptResult(BaseModel):
    student_name: str | None
    student_name_bbox: list[float] | None   # [x,y,w,h] cắt ảnh cắt họ tên đặt cạnh tên khai báo
    class_name: str | None                  # "10A4"
    class_bbox: list[float] | None          # [x,y,w,h] cắt ảnh cắt lớp
    grade_level: int | None                 # 10/11/12 tách từ class_name
    subjects: list[SubjectScore]            # code chuẩn: TOAN, VAN, ANH, LY, HOA, SINH, SU, DIA, KTPL, TIN, CNCN, CNNN, TRUNG
    boxes: list[Box]                        # cls, bbox[x,y,w,h], text, conf -> vẽ overlay & crop
    model_version: str
    elapsed_ms: int

class SubjectScore(BaseModel):
    code: str
    raw_name: str
    hk1: float | None
    hk2: float | None
    cn: float | None
    conf: float
    cell_bbox: list[float] | None           # Tọa độ ô CN [x,y,w,h] để cắt ảnh mini đặt cạnh ô điểm!
    hk1_bbox: list[float] | None
    hk2_bbox: list[float] | None

class OCRProvider(Protocol):
    def extract(self, image_bytes: bytes) -> TranscriptResult: ...
```

### 7.2. Pipeline xử lý ảnh & Gióng hàng 6 lớp (tối ưu cho đề tài NCKH)
1. **Hỗ trợ PDF & Tiền xử lý:** Nếu thí sinh tải `.pdf`, tách trang thành ảnh (`pypdfium2`). Tự động xoay đúng chiều theo **EXIF orientation**; trong khung `bang_diem` thực hiện **nắn thẳng góc nghiêng nhẹ (deskew)** trước khi gióng hàng.
2. **Gióng hàng bảng điểm (4 lớp trong bảng):**
   - **Tên môn nhiều dòng:** Ghép `o_diem` với `ten_mon` theo tỷ lệ giao nhau theo trục Y (`y_overlap`), không chỉ dùng khoảng cách tâm Y.
   - **Tách đúng 3 cột `HK1 | HK2 | CN`:** Lọc theo `tieu_de_cot` từ trái sang phải (bỏ qua cột thứ 4 *Sau KT lại* và cột chữ ký GV); nếu thiếu box `tieu_de_cot` do mờ, dùng phân cụm 1 chiều theo trục X (`cluster_1d`) để chia 3 cột.
   - **Chuẩn hóa điểm (`o_diem`):** `"8,5" → 8.5`, `"86" → 8.6` (trừ `10`), giữ nguyên `"Đ" / "Đạt" / "CĐ"`.
   - **Kiểm tra chéo công thức:** Nếu đọc đủ 3 cột, kiểm tra `|(HK1 + 2×HK2)/3 − CN| > 0.16` → đánh dấu cảnh báo `FORMULA_ANOMALY` ngay cả khi độ tin cậy OCR cao.
3. **Hiển thị ảnh cắt cạnh ô điểm:** Frontend dùng `cell_bbox` (+ đệm 3px) vẽ trực tiếp **ảnh cắt mini trên `<canvas>`** ngay bên cạnh ô điểm (tốn 0 dung lượng lưu trữ thêm).

| Provider | Khi nào dùng | Cách bật |
| :--- | :--- | :--- |
| `MockProvider` | Đang dựng phần mềm | `OCR_PROVIDER=mock` – trả điểm giả hợp lý + `cell_bbox` khớp với ảnh học bạ mẫu |
| `RapidOCRProvider` | Tạm thời trước khi có model riêng | `OCR_PROVIDER=rapid` – tái dùng logic `auto_preannotate.py` trong HocBa_Studio |
| `PaddleProvider` | **Train xong** | `OCR_PROVIDER=paddle`, `OCR_DET_MODEL_DIR=...`, `OCR_REC_MODEL_DIR=...`, `OCR_DEVICE=gpu` |

Ánh xạ tên môn về mã chuẩn dùng bảng biến thể (`Vật lý`/`Vật lí` → `LY`; `GDCD`/`GD kinh tế và pháp luật` → `KTPL`; `Ngoại ngữ 1` hoặc `Ngoại ngữ 1 (Tiếng Anh)` → `ANH`; nếu học bạ chỉ ghi chung `Công nghệ` → mặc định map `CNCN`). Khi tính bảng tổ hợp chung cho thí sinh, gộp hiển thị các mã trùng 3 môn (như `A10` và `X05` đều là `TOAN, LY, KTPL`), nhưng vẫn giữ đủ mã khi lọc theo từng ngành. Mọi thứ còn lại của phần mềm **không phụ thuộc** vào việc model là gì.

### 7.3. Bộ chỉ số đánh giá thực nghiệm NCKH (`scripts/eval_ocr.py`)
- **Detection (PicoDet):** `Precision`, `Recall`, `mAP@0.5` cho từng lớp trong 6 lớp.
- **End-to-End:** `Cell Exact Match (%)` (đúng cả vị trí Môn × Học kỳ lẫn điểm số), độ chính xác `ho_ten` / `lop`, tốc độ xử lý trung bình (`ms/ảnh`), và **Tỷ lệ sửa tay (`Human Correction Rate %`)** thống kê trực tiếp trên Dashboard Admin.

---

## 8. Trợ lý tuyển sinh & cách "train" câu hỏi thường gặp

### Kiến trúc
1. **Chuẩn hóa tiếng Việt:** NFC, bỏ dấu song song, từ điển viết tắt (`hb→học bạ`, `nv→nguyện vọng`, `đk→đăng ký`, `cntt→công nghệ thông tin`, `kv→khu vực`, `ko→không`…), nhận diện thực thể: **mã ngành** (`\d{7}(TL)?`), **tên ngành** (khớp mờ với 45 ngành), **tổ hợp** (`[A-DX]\d{2}`), mã hồ sơ (`MDA\d{2}-\d{6}`), CCCD.
2. **Phân loại ý định:** TF-IDF (word 1–2 gram + char 3–5 gram) + LogisticRegression, ~28 ý định (xem `faq_seed.json`).
3. **Trả lời:**
   - Ý định tra cứu động (`benchmark_lookup`, `combo_lookup`, `my_status`, `deadline`, các ý định cán bộ) → **truy vấn SQL** trả số liệu chính xác (không để LLM bịa điểm chuẩn).
   - Ý định hướng dẫn → **truy hồi lai** BM25 + TF-IDF trên bảng `knowledge_docs` (FAQ + văn bản hướng dẫn) → trả câu trả lời mẫu.
   - Cán bộ bật *AI nâng cao* → gửi ngữ cảnh văn bản (không gửi ảnh, không gửi CCCD) cho Gemini để tóm tắt/soạn thông báo.
4. **Bảo vệ:** thí sinh chỉ truy vấn được `WHERE user_id = me`; hỏi người khác → `privacy_blocked`; ngoài phạm vi → `out_of_scope`; độ tin cậy ý định < 0,45 → đề nghị *"Gửi câu hỏi cho cán bộ hỗ trợ"* (tạo ticket).

### Quy trình train câu hỏi thường gặp
1. **Gốc:** mỗi ý định 25–30 câu viết tay (đã có 4–5 câu/ý định trong `faq_seed.json`, cần bổ sung).
2. **Sinh biến thể tự động:** bỏ dấu, viết tắt, thêm từ đệm (*ạ, ơi, cho em hỏi*), thay tên ngành/tổ hợp/ngành ngẫu nhiên từ 45 ngành → ~200 câu/ý định.
3. **Đánh giá:** GroupKFold 5 phần theo câu gốc, mục tiêu macro-F1 ≥ 90%; xuất confusion matrix vào báo cáo NCKH.
4. **Vòng lặp vận hành:** mọi câu hỏi được log vào `chat_logs`; câu bot trả lời *không chắc* hoặc thí sinh bấm 👎 vào hàng *"Cần bổ sung"* ở mục Hỗ trợ → cán bộ SUPPORT gán ý định/viết câu trả lời → MANAGER duyệt → nút **Huấn luyện lại** (job nền, ~10 giây) → model mới tự nạp không cần khởi động lại server.

---

## 9. Cơ sở dữ liệu (PostgreSQL — khởi tạo ở Giai đoạn 1)

> **Trạng thái hiện tại:** Đây là bản thiết kế lược đồ; **PostgreSQL chưa được dựng** cho đến khi chạy `Prompt 1` (Docker Compose + Alembic migration + seed từ `/seed/*.json`).

Giữ các bảng cũ (`users`, `admission_profiles`, `transcript_documents`, `transcript_scores`, `application_wishes`, `verification_alerts`, `knowledge_docs`, `chat_logs`) và thêm:

| Bảng | Cột chính & Mục đích |
| :--- | :--- |
| `roles`, `permissions`, `role_permissions`, `user_roles`, `user_scopes` | `role_id`, `scope_type` (`ALL`/`FACULTY`/`MAJOR`/`ROUND`), `scope_value` — RBAC phân cấp + phạm vi dữ liệu |
| `admission_rounds` | `id`, `code`, `name`, `start_at`, `end_at`, `is_locked`, `status` — Đợt tuyển sinh |
| `faculties` | `id`, `code`, `name` — Khoa (để phân công theo khoa) |
| `high_schools` | `id`, `code`, `name`, `province_code`, `priority_area` (`KV1`/`KV2-NT`/`KV2`/`KV3`) — Danh mục trường THPT tự điền khu vực |
| `majors` | `code`, `name`, `quota`, `faculty_id`, `round_id`, `accepted_combinations` (JSONB), `benchmark_ref`, `year` |
| `subject_combinations`, `subjects`, `priority_areas`, `priority_groups` | Danh mục chuẩn hóa (34 tổ hợp, 13 môn, mức ưu tiên) |
| `ocr_jobs` | `id`, `document_id`, `status` (`queued`/`running`/`done`/`failed`), `model_version`, `elapsed_ms`, `error_msg` |
| `review_assignments` | `profile_id`, `reviewer_id`, `claimed_at`, `expires_at`, `sla_due_at` — Khóa hồ sơ duyệt song song |
| `review_actions` | `id`, `profile_id`, `actor_id`, `action` (`APPROVE`/`NEED_UPDATE`/`PROPOSE_REJECT`/`REJECT`), `reason`, `created_at` |
| `support_tickets`, `ticket_messages` | `id`, `user_id`, `profile_id`, `status`, `assigned_to` — Phiếu hỗ trợ thí sinh |
| `notifications`, `notification_templates` | `id`, `channel`, `recipient`, `template_code`, `status`, `sent_at` — Email/SMS |
| `audit_logs` | `id`, `actor_id`, `action`, `resource_type`, `resource_id`, `ip`, `created_at` (append-only) |
| `data_exports`, `data_imports` | `id`, `actor_id`, `job_type`, `file_key`, `status`, `created_at` — Lịch sử import/export |
| `ocr_corrections` (view) | `score_id`, `document_id`, `ocr_cn`, `confirmed_cn`, `cell_bbox` — Ô bị sửa → dữ liệu train lại |
| `intent_models` | `id`, `version`, `macro_f1`, `model_path`, `is_active`, `trained_at` — Phiên bản model ý định |

Mã hồ sơ: `MDA{YY}-{seq:06d}` sinh từ sequence riêng theo năm.

---

## 10. Lộ trình dựng (song song với việc train OCR)

| Giai đoạn | Nội dung | Kết quả |
| :-: | :--- | :--- |
| 1 | Khởi tạo monorepo, Docker Compose (Postgres, Redis, MinIO), migration, seed 45 ngành + tổ hợp + FAQ, auth (Google/email/SĐT), RBAC | Đăng nhập được 6 vai trò |
| 2 | Cổng thí sinh 5 bước + `MockProvider` + hàng đợi job + công cụ tính điểm + tra cứu điểm chuẩn | Thí sinh nộp được hồ sơ đầy đủ |
| 3 | Cổng cán bộ: Tổng quan, Hàng đợi duyệt (claim/lock), Tất cả hồ sơ, Phân công, cảnh báo | Nhiều cán bộ duyệt song song |
| 4 | Trung tâm dữ liệu, Xét tuyển & mô phỏng điểm chuẩn, Thông báo, Nhật ký & cấu hình | Vận hành trọn mùa tuyển sinh |
| 5 | Trợ lý tuyển sinh (thí sinh + cán bộ), Hỗ trợ/ticket, train ý định, nút huấn luyện lại | Chatbot có F1 báo cáo được |
| 6 | Kiểm thử tải k6, bảo mật (OWASP), sao lưu/khôi phục | Sẵn sàng go-live |
| 7 | **Train OCR xong → cài `PaddleProvider`**, đặt `OCR_PROVIDER=paddle`, so sánh độ chính xác trên tập test | Hoàn thiện |

> [!IMPORTANT]
> Trước khi go-live cần Ban tuyển sinh xác nhận: mã các tổ hợp X** trong `combinations.json`, điều kiện bổ sung từng ngành, số nguyện vọng tối đa, lệ phí, hotline — các mục đánh dấu `[CẦN XÁC NHẬN]` trong `faq_seed.json`.
