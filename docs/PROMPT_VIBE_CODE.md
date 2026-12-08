# Bộ prompt dựng phần mềm Cổng xét tuyển học bạ MDA

**Cách dùng:** Mở thư mục `c:\Hệ thống học bạ` bằng công cụ AI code (Antigravity, Cursor…). Gửi **Prompt 0** trước (bối cảnh chung), rồi lần lượt **Prompt 1 → 7**. Mỗi prompt là một giai đoạn; chạy xong, kiểm tra chạy được rồi mới sang prompt tiếp theo.

> Mẹo: Với Antigravity có thể dùng `/goal` cho từng giai đoạn để agent làm kỹ đến khi xong; dùng `/plan` nếu muốn duyệt kế hoạch trước khi viết code.

---

## Prompt 0 – Bối cảnh chung (gửi đầu tiên, giữ nguyên cho cả dự án)

```text
Bạn là kỹ sư full-stack. Chúng ta dựng "Cổng xét tuyển học bạ" cho Trường Đại học Mỏ - Địa chất (mã trường MDA). Đọc kỹ các file sau trước khi làm bất cứ việc gì:
- docs/BAO_CAO_THIET_KE_HUMG.md  (thiết kế đầy đủ: luồng, phân quyền, 11 mục admin, CSDL, kiến trúc, plug-in đọc học bạ, trợ lý)
- seed/majors_2026.json           (45 ngành, tổ hợp, điểm chuẩn tham khảo, điều kiện)
- seed/combinations.json          (tổ hợp -> 3 môn, mức ưu tiên)
- seed/faq_seed.json              (câu hỏi thường gặp cho trợ lý)
- assets/humg_header_logo.png, assets/humg_60nam_banner.jpg (logo, banner)
- ui-prototype.html               (bản mẫu giao diện cũ của trường khác: chỉ tham khảo bố cục, KHÔNG giữ thương hiệu/chữ kỹ thuật)
- HocBa_Studio/auto_preannotate.py (logic đọc học bạ tạm thời bằng RapidOCR)

RÀNG BUỘC BẮT BUỘC:
1. Stack: monorepo
   /frontend  Next.js 14 (App Router, TypeScript) + Tailwind + shadcn/ui + TanStack Query + react-hook-form + zod
   /backend   Python 3.11 FastAPI + SQLAlchemy 2 (async) + Alembic + Pydantic v2 + arq (hàng đợi Redis)
   /infra     docker-compose: postgres:16, pgbouncer, redis:7, minio, nginx
   Cấu hình bằng .env (có .env.example). Một lệnh `docker compose up` chạy được toàn bộ.
2. Thương hiệu: "TRƯỜNG ĐẠI HỌC MỎ - ĐỊA CHẤT", khẩu hiệu "Đoàn kết - Liêm chính - Trách nhiệm - Sáng tạo - Chất lượng", logo trong /assets. Màu: primary #1E4FA3, primary-dark #0B2E6B, accent #F08A24, nền #F5F7FB. Font: Be Vietnam Pro. Toàn bộ giao diện tiếng Việt.
3. GIAO DIỆN THÍ SINH TUYỆT ĐỐI KHÔNG có các chữ: OCR, AI, mô hình, PicoDet, PaddleOCR, bounding box, độ tin cậy, PostgreSQL, RAG, BM25. Dùng ngôn ngữ thao tác bình thường: "Tải ảnh học bạ", "Đang đọc học bạ...", "Hệ thống đã tự điền điểm, bạn vui lòng kiểm tra lại", "Vui lòng kiểm tra lại ô này", "Trợ lý tuyển sinh".
4. Công thức: ĐTB môn = (CN lớp 10 + CN lớp 11 + CN lớp 12)/3 (làm tròn 2 chữ số). Điểm 3 môn = tổng ĐTB 3 môn của tổ hợp. Ưu tiên = khu vực + đối tượng; nếu điểm 3 môn >= 22.5 thì ưu tiên = ((30 - điểm 3 môn)/7.5) * ưu tiên. Tổng = điểm 3 môn + ưu tiên (tối đa 30). Đủ điều kiện khi điểm 3 môn >= 18 và hạnh kiểm 3 năm >= Khá. Viết thành module thuần backend/app/scoring.py + bản TypeScript tương đương frontend/lib/scoring.ts, có unit test giống hệt nhau.
5. Đọc học bạ là PLUG-IN theo đúng interface OCRProvider/TranscriptResult trong mục 7 của báo cáo. Hiện tại dùng MockProvider (OCR_PROVIDER=mock). Không chỗ nào khác trong code được phụ thuộc vào thư viện OCR cụ thể.
6. Phân quyền RBAC: CANDIDATE, SUPPORT, REVIEWER, ADMISSION_MANAGER, SUPER_ADMIN với ma trận quyền và phạm vi dữ liệu (theo ngành/khoa/đợt) như mục 4 của báo cáo. Kiểm tra quyền ở backend, không chỉ ẩn nút ở frontend. Mọi thao tác nhạy cảm ghi audit_logs.
7. Chịu tải lớn: API stateless; upload ảnh trực tiếp lên MinIO bằng presigned URL; đọc học bạ chạy job nền qua Redis, client nhận kết quả qua SSE (fallback polling); hàng đợi duyệt dùng SELECT ... FOR UPDATE SKIP LOCKED + claim 15 phút; cache danh mục bằng Redis; rate limit; phân trang server-side mọi danh sách.
8. Bảo mật: JWT access 15 phút + refresh token httpOnly; bcrypt; mã hóa CCCD/SĐT bằng pgcrypto; ảnh chỉ truy cập qua URL ký 5 phút; CORS chặt; validate mọi input.
9. Chất lượng: code có type, chia module rõ ràng, có test (pytest, vitest), có seed script, có README chạy dự án. Sau mỗi giai đoạn phải chạy được và tự kiểm tra bằng test/curl.

Hãy xác nhận đã hiểu, liệt kê cấu trúc thư mục dự kiến và các giai đoạn, CHƯA viết code.
```

---

## Prompt 1 – Nền móng: hạ tầng, CSDL, đăng nhập, phân quyền

```text
Giai đoạn 1. Làm:
1. Tạo monorepo /frontend /backend /infra, docker-compose (postgres16 + pgbouncer, redis7, minio + bucket "hocba", nginx reverse proxy có route /storage/ -> minio:9000 và biến MINIO_PUBLIC_ENDPOINT để trình duyệt upload presigned URL trực tiếp), .env.example, Makefile (make up, make migrate, make seed, make test).
2. Backend: cấu trúc app/{core,db,models,schemas,api,services,ocr,scoring,chat,workers}. SQLAlchemy models + Alembic migration cho TOÀN BỘ bảng trong mục 9 của báo cáo (kể cả bảng cũ và high_schools). Bật extension pgcrypto, unaccent, pg_trgm; index GIN cho họ tên không dấu; unique (cccd, round_id).
3. Seed script: đọc seed/majors_2026.json, seed/combinations.json, seed/faq_seed.json; tạo 1 đợt "Đợt 1 - 2026" đang mở; tạo dữ liệu mẫu high_schools (gắn sẵn priority_area); tạo tài khoản mẫu cho 5 vai trò (mật khẩu trong .env.example); tạo 7 khoa và gán ngành vào khoa hợp lý.
4. Auth: đăng ký/đăng nhập email+mật khẩu, SĐT+OTP (provider OTP giả lập in ra log ở môi trường dev), Google OAuth (cấu hình qua env), quên mật khẩu, refresh token, đăng xuất. Rate limit OTP 5 lần/giờ.
5. RBAC: bảng roles/permissions/user_roles/user_scopes, dependency FastAPI require(permission, scope=...), middleware ghi audit_logs.
6. Frontend: layout chung (header logo + tên trường + khẩu hiệu giống assets/humg_header_logo.png), trang đăng nhập/đăng ký 3 cách, điều hướng theo vai trò (/thi-sinh/* cho CANDIDATE, /can-bo/* cho cán bộ).
7. Test: pytest cho auth + RBAC (mỗi vai trò thử truy cập endpoint không được phép phải trả 403).
Kết thúc: chạy docker compose up, migrate, seed, test; in hướng dẫn đăng nhập thử.
```

---

## Prompt 2 – Trang công khai + công cụ tính điểm

```text
Giai đoạn 2. Làm:
1. backend/app/scoring.py + frontend/lib/scoring.ts theo đúng công thức ở Prompt 0, kèm hàm: tính ĐTB môn, điểm mọi tổ hợp có đủ môn, ưu tiên giảm dần, kiểm tra điều kiện, nhãn khả năng so với điểm chuẩn (Cao >= chuẩn+1, Khá trong ±1, Thấp < chuẩn-1, Chưa đủ điều kiện). Unit test 20 ca (có ca biên 22.5, 18.0, điểm 30).
2. API công khai (cache Redis 10 phút): GET /public/majors?q= (tìm theo tên/mã, không dấu), GET /public/combinations, GET /public/rounds/current.
3. Trang chủ: banner assets/humg_60nam_banner.jpg, thời gian đợt, 3 nút lớn (Đăng ký xét tuyển, Tra cứu điểm chuẩn, Hướng dẫn đăng ký).
4. Trang "Điểm chuẩn theo phương thức Điểm học bạ năm 2026": ô "Nhập tên/mã ngành bạn muốn tìm kiếm:", bảng STT | Mã ngành | Tên ngành | Tổ hợp môn | Điểm chuẩn | Ghi chú; rê chuột vào mã tổ hợp hiện 3 môn. Responsive (mobile thành dạng thẻ).
5. Trang "Tính điểm thử" (không cần đăng nhập): nhập điểm CN 13 môn × 3 lớp, chọn khu vực/đối tượng → hiện bảng điểm các tổ hợp và danh sách ngành phù hợp (sắp theo chênh lệch với điểm chuẩn).
6. Trang "Hướng dẫn đăng ký": 5 bước của cổng + bước bắt buộc đăng ký nguyện vọng trên Cổng Bộ GD&ĐT với mã trường MDA, điều kiện 18 điểm và hạnh kiểm Khá.
```

---

## Prompt 3 – Cổng thí sinh 5 bước + plug-in đọc học bạ (Mock)

```text
Giai đoạn 3. Làm:
1. Plug-in đọc học bạ trong backend/app/ocr/: base.py (TranscriptResult gồm cả student_name_bbox, class_bbox; SubjectScore gồm cell_bbox, hk1_bbox, hk2_bbox; OCRProvider), mock_provider.py (sinh điểm hợp lý 6.0-9.8 cho 13 môn, họ tên lấy từ hồ sơ, lớp đúng khối, bbox giả khớp lưới ảnh học bạ mẫu để cắt ảnh mini chuẩn; biến MOCK_ERROR_RATE để sinh ngẫu nhiên lệch tên/sai lớp/ô độ tin cậy thấp/lệch công thức), rapid_provider.py (bọc logic HocBa_Studio/auto_preannotate.py, map tên môn về mã chuẩn), factory get_provider() đọc OCR_PROVIDER. subject_mapping.py: bảng biến thể tên môn -> mã chuẩn (lưu ý: "Công nghệ" chung -> CNCN, "Ngoại ngữ 1" -> ANH). Hỗ trợ upload .pdf (tách trang bằng pypdfium2 thành ảnh trước khi chạy provider) và tự xoay EXIF.
2. Luồng job: POST /candidate/uploads/presign (ký bằng MINIO_PUBLIC_ENDPOINT) -> client PUT ảnh/PDF lên MinIO qua Nginx /storage/ -> POST /candidate/transcripts {grade, object_key} tạo ocr_jobs và enqueue arq -> worker gọi provider, lưu transcript_documents + transcript_scores (giữ cả ocr_cn, confirmed_cn, cell_bbox), tính pHash, kiểm tra công thức |(HK1+2*HK2)/3 - CN| > 0.16, sinh cảnh báo -> GET /candidate/transcripts/{id}/events (SSE) báo xong.
3. Wizard /thi-sinh/dang-ky gồm 5 bước có thanh tiến trình, tự lưu nháp mỗi 3 giây:
   B1 Thông tin cá nhân (đủ trường như mục 2 báo cáo, tỉnh->xã, chọn Trường THPT từ high_schools để tự điền khu vực ưu tiên, đối tượng, hạnh kiểm 3 năm).
   B2 Học bạ (TRỌNG TÂM ĐỐI CHIẾU): 3 thẻ Lớp 10/11/12 (nhận JPG/PNG/WebP/PDF), nén ảnh phía client (<=2500px), spinner "Đang đọc học bạ...", bố cục 2 cột:
      - Trái: ảnh học bạ gốc (zoom/pan, bấm vào ô điểm hoặc ảnh cắt nhỏ thì cuộn/phóng tới đúng dòng môn).
      - Phải: bảng 13 môn x 3 lớp + cột ĐTB. ĐẶC BIỆT: ngay bên cạnh mỗi ô nhập điểm CN (và cạnh dòng xác nhận Họ tên/Lớp) vẽ trực tiếp Ô ẢNH CẮT MINI trên <canvas> từ ảnh gốc theo cell_bbox (+ đệm 3px) để thí sinh đối chiếu 1:1 ngay tại chỗ không cần đảo mắt! Ô cần kiểm tra (độ tin cậy thấp hoặc lệch ĐTB) tô viền vàng + tooltip "Vui lòng kiểm tra lại ô này"; ô đã sửa có icon bút chì. Nếu ảnh tải lên nhầm lớp hoặc lệch họ tên, hiện thông báo nhắc ngay sau 3 giây. Có nút "Nhập tay".
   B3 Ngành & tổ hợp: bảng điểm các tổ hợp của bạn (gộp hiển thị tổ hợp trùng môn như A10/X05 để không lặp); danh sách nguyện vọng kéo-thả đổi thứ tự; combobox ngành có tìm kiếm; tổ hợp chỉ lấy của ngành đó và mặc định tổ hợp điểm cao nhất; mỗi NV hiện Điểm 3 môn · Ưu tiên · Tổng · Điểm chuẩn tham khảo · nhãn khả năng; khối "Ngành phù hợp với bạn".
   B4 Minh chứng ưu tiên (tùy chọn).
   B5 Xem lại, tick cam đoan, Turnstile, Nộp -> mã hồ sơ MDA26-000123, email xác nhận.
   Backend tính lại toàn bộ điểm khi nộp (không tin điểm từ client) và chạy bộ cảnh báo.
4. /thi-sinh/ho-so: stepper Đã nộp -> Đang duyệt -> Kết quả sơ tuyển -> Xác nhận nhập học, ghi chú của cán bộ, Cập nhật hồ sơ (chỉ khi Chờ duyệt/Yêu cầu bổ sung và đợt còn mở), nút Xác nhận nhập học & Tải giấy báo khi đã công bố trúng tuyển, Tải phiếu PDF (WeasyPrint), khung nhắc đăng ký NV trên Cổng Bộ.
5. Rà soát lại toàn bộ chữ trên giao diện thí sinh: không được xuất hiện từ cấm ở Prompt 0. Viết 1 test e2e Playwright đi hết 5 bước.
```

---

## Prompt 4 – Cổng cán bộ: duyệt song song, phân công, cảnh báo

```text
Giai đoạn 4. Làm layout /can-bo với sidebar 11 mục như mục 5 của báo cáo (ẩn mục theo quyền). Trong giai đoạn này hoàn thiện:
1. Tổng quan: KPI theo đợt, biểu đồ hồ sơ theo ngày, top ngành NV1, cảnh báo đỏ/vàng, tỷ lệ sửa tay (%) trên tổng số ô trích xuất, bảng tiến độ từng cán bộ (Recharts). Số liệu từ materialized view làm mới 2 phút.
2. Hàng đợi duyệt: nút "Nhận hồ sơ tiếp theo" (FOR UPDATE SKIP LOCKED, claim 15 phút, tự gia hạn khi đang thao tác, tự nhả khi hết hạn bằng job định kỳ). Màn đối soát: banner cảnh báo, ảnh học bạ 3 lớp có lớp phủ vùng đánh dấu (bật/tắt), bảng so sánh [Ảnh cắt mini của ô] | [Máy đọc] | [Thí sinh nhập] (tô màu ô lệch), vùng cắt họ tên & lớp trên ảnh đặt cạnh thông tin khai báo. Hành động: Duyệt, Yêu cầu bổ sung (chọn lý do mẫu + ghi chú -> gửi thông báo), Đề xuất từ chối (cần MANAGER xác nhận). Phím tắt A/R/N.
3. Tất cả hồ sơ: bảng phân trang server, lọc theo đợt/ngành/trạng thái/loại cảnh báo/cán bộ, tìm theo mã/CCCD/tên không dấu/SĐT, trang chi tiết có tab Lịch sử (review_actions + audit). SUPPORT chỉ thấy bản che CCCD và không thấy ảnh.
4. Phân công: nhóm cán bộ, gán phạm vi theo ngành/khoa, chia tự động round-robin theo tải, SLA, chuyển/thu hồi hồ sơ, cảnh báo hồ sơ quá SLA.
5. Bộ cảnh báo đầy đủ 7 loại ở mục 6 báo cáo (rapidfuzz cho họ tên đã chuẩn hóa, pHash cho trùng ảnh), ngưỡng đọc từ cấu hình.
6. Test: 2 reviewer gọi "Nhận hồ sơ tiếp theo" đồng thời 100 lần không bao giờ nhận trùng hồ sơ.
```

---

## Prompt 5 – Trung tâm dữ liệu, xét tuyển, thông báo, người dùng, nhật ký

```text
Giai đoạn 5. Hoàn thiện các mục còn lại của cổng cán bộ:
1. Trung tâm dữ liệu với 7 tab đúng mục 5 báo cáo: Danh mục (CRUD + import/export Excel bằng openpyxl, có file mẫu, kiểm tra lỗi từng dòng trước khi ghi, lưu phiên bản theo năm), Đợt tuyển sinh, Dữ liệu thí sinh (export CSV/Excel theo bộ lọc chạy job nền, link tải ký hạn), Chất lượng dữ liệu, Kho ảnh, Dữ liệu đọc học bạ (xuất các ô bị sửa thành COCO/CSV phục vụ train lại), Sao lưu (nút backup thủ công + lịch, khôi phục chỉ SUPER_ADMIN).
2. Xét tuyển & điểm chuẩn: nhập chỉ tiêu; mô phỏng lọc ảo (xét NV theo thứ tự ưu tiên, điểm cao xuống, đủ điều kiện, tie-break theo điểm Toán rồi NV nhỏ hơn); hiện điểm chuẩn dự kiến và số trúng tuyển từng ngành; khóa & công bố (chỉ MANAGER, có xác nhận 2 bước -> tự động cập nhật trạng thái hồ sơ thí sinh sang Kết quả sơ tuyển và gửi email thông báo hàng loạt).
3. Thông báo: mẫu email/SMS có biến {{ho_ten}} {{ma_ho_so}} {{ly_do}}, gửi hàng loạt theo bộ lọc qua job nền, lịch sử gửi. Dev dùng Mailpit trong docker-compose.
4. Người dùng & phân quyền: tạo/khóa tài khoản cán bộ, gán vai trò + phạm vi, bắt buộc 2FA TOTP cho SUPER_ADMIN và ADMISSION_MANAGER.
5. Nhật ký & cấu hình: xem audit_logs (lọc theo người, hành động, thời gian), cấu hình ngưỡng cảnh báo, OCR_PROVIDER đang dùng + model_version (chỉ hiển thị, đổi qua env), bật/tắt AI nâng cao.
```

---

## Prompt 6 – Trợ lý tuyển sinh + huấn luyện câu hỏi thường gặp

```text
Giai đoạn 6. Làm theo mục 8 của báo cáo:
1. backend/app/chat/: normalizer.py (NFC, bỏ dấu song song, từ điển viết tắt tuyển sinh, NER: mã ngành \d{7}(TL)?, tên ngành khớp mờ với 45 ngành, tổ hợp [A-DX]\d{2}, mã hồ sơ MDA\d{2}-\d{6}, CCCD 12 số), intent_classifier.py (FeatureUnion word 1-2gram + char_wb 3-5gram TF-IDF + LogisticRegression class_weight=balanced), retriever.py (BM25 + TF-IDF cosine trên knowledge_docs, cache trong RAM, làm mới khi FAQ đổi), handlers.py (mỗi intent động gọi SQL: benchmark_lookup, combo_lookup, my_status chỉ WHERE user_id = current_user, deadline, staff_*), llm.py (Gemini, chỉ cho cán bộ khi bật AI nâng cao, chỉ gửi văn bản, không gửi ảnh/CCCD).
2. Huấn luyện: scripts/augment_faq.py sinh biến thể từ seed/faq_seed.json (bỏ dấu, viết tắt, từ đệm, thay tên ngành/tổ hợp ngẫu nhiên) -> ~200 câu/intent; scripts/train_intent.py đánh giá GroupKFold 5 phần theo câu gốc, in macro-F1, lưu confusion matrix PNG và model .pkl kèm phiên bản vào intent_models. Bổ sung thêm câu gốc cho đủ 25 câu/intent.
3. Guard: thí sinh hỏi hồ sơ người khác -> privacy_blocked; ngoài phạm vi -> out_of_scope; độ tin cậy < 0.45 -> đề nghị "Gửi câu hỏi cho cán bộ hỗ trợ" tạo support_tickets.
4. Giao diện: widget nổi góc phải dưới cho thí sinh (tiêu đề "Trợ lý tuyển sinh", chip gợi ý: "Cách đăng ký", "Chụp học bạ thế nào?", "Điểm tự điền bị sai", "Hồ sơ của em duyệt chưa?", "Điểm chuẩn CNTT"), có nút 👍/👎. Trang "Trợ lý cán bộ" toàn màn hình: chip truy vấn nhanh, mỗi câu trả lời có hộp thu gọn "Dữ liệu đối chiếu", nút chuyển Chế độ nhanh / AI nâng cao.
5. Mục Hỗ trợ & Kho tri thức (cổng cán bộ - gồm 2 tab): Tab 1 Hỗ trợ thí sinh (danh sách ticket, câu bot trả lời kém 👎 hoặc độ tin cậy thấp -> SUPPORT gán intent/viết câu trả lời -> MANAGER duyệt -> nút "Huấn luyện lại" chạy job nền và hot-reload model); Tab 2 Kho tri thức (CRUD FAQ/văn bản hướng dẫn, đánh dấu [CẦN XÁC NHẬN]).
```

---

## Prompt 7 – Kiểm thử tải, bảo mật, đóng gói

```text
Giai đoạn 7:
1. Kịch bản k6: 2.000 người dùng đồng thời (xem điểm chuẩn, đăng nhập, lưu nháp, upload 3 ảnh, nộp hồ sơ), 50 cán bộ duyệt song song. Mục tiêu p95 API < 300ms, không lỗi 5xx, job đọc học bạ p95 < 8s với 4 worker mock. Báo cáo kết quả và tối ưu (index, cache, số worker gunicorn, pool pgbouncer).
2. Rà soát bảo mật theo OWASP Top 10: IDOR (thí sinh A không đọc được hồ sơ B, cán bộ ngoài phạm vi không đọc được), upload chỉ nhận JPG/PNG/WebP/PDF <=10MB kiểm tra magic bytes, rate limit, header bảo mật.
3. docker-compose.prod.yml (nhiều bản API + worker, healthcheck, restart policy), script backup/restore, README triển khai.
4. Viết docs/HUONG_DAN_CAM_MODEL.md: cách cài PaddleProvider khi train xong (đường dẫn det/rec model, OCR_PROVIDER=paddle, OCR_DEVICE=gpu, chạy scripts/eval_ocr.py xuất bảng Precision/Recall/mAP@0.5 cho từng lớp trong 6 lớp + Cell Exact Match % + Latency ms/ảnh cho báo cáo NCKH).
```

---

## Prompt 8 – (Khi train OCR xong) Cắm model thật

```text
Model đã train xong: detection (PicoDet, 6 lớp: bang_diem, tieu_de_cot, ten_mon, o_diem, ho_ten, lop) tại <ĐƯỜNG_DẪN_DET>, recognition (PaddleOCR) tại <ĐƯỜNG_DẪN_REC>.
Hãy viết backend/app/ocr/paddle_provider.py cài OCRProvider:
1. Tiền xử lý: tự xoay EXIF; chạy detection (PicoDet) -> lấy ho_ten (+ student_name_bbox), lop (+ class_bbox), bang_diem, tieu_de_cot, ten_mon, o_diem.
2. Trong vùng bang_diem: nắn thẳng góc nghiêng nhẹ (deskew) nếu cần; lọc đúng 3 cột HK1/HK2/CN từ tieu_de_cot (bỏ qua cột thứ 4 'Sau KT lại' & cột chữ ký; fallback cluster_1d theo trục X nếu thiếu tiêu đề cột); ghép o_diem vào ten_mon theo tỷ lệ giao nhau trục Y (y_overlap) để xử lý đúng môn dài 2-3 dòng.
3. Chạy recognition (PaddleOCR) từng ô -> chuẩn hóa điểm ("8,5"->8.5, "86"->8.6 trừ 10, giữ nguyên "Đ"/"Đạt"/"CĐ") -> map tên môn bằng subject_mapping -> trả TranscriptResult kèm đầy đủ cell_bbox, hk1_bbox, hk2_bbox.
4. Nạp model một lần khi worker khởi động. Thêm vào worker image (Dockerfile.worker-gpu). Chạy scripts/eval_ocr.py trên tập test ảnh thật để xuất Precision/Recall/mAP@0.5 từng lớp (6 lớp), Cell Exact Match (%) và tốc độ ms/ảnh. Không sửa bất kỳ phần nào khác của hệ thống.
```
