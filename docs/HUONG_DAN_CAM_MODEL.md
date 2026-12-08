# Hướng dẫn cắm Model OCR thật (PicoDet 6 lớp + PaddleOCR)

Tài liệu này hướng dẫn tích hợp model đọc học bạ thật vào hệ thống sau khi quá trình huấn luyện hoàn tất mà **không cần sửa bất kỳ phần nào khác** của backend hay giao diện.

---

## 1. Kiến trúc Plug-in & 6 lớp nhận diện

Hệ thống giao tiếp với bộ đọc học bạ duy nhất qua hợp đồng `OCRProvider` tại `backend/app/ocr/base.py`:

- **6 lớp Detection (PicoDet):**
  1. `bang_diem`: Khung bảng điểm chính (dùng để deskew nắn thẳng góc nghiêng nhẹ).
  2. `tieu_de_cot`: Tiêu đề cột (`HK1`, `HK2`, `CN`; tự động bỏ qua cột thứ 4 *Sau KT lại* và cột chữ ký GV; fallback `cluster_1d` theo trục X nếu tiêu đề mờ).
  3. `ten_mon`: Tên môn học (ghép với `o_diem` bằng tỷ lệ giao nhau trục Y `y_overlap` để xử lý chính xác môn dài 2–3 dòng như *Giáo dục kinh tế và pháp luật*).
  4. `o_diem`: Các ô điểm số (trả về `cell_bbox`, `hk1_bbox`, `hk2_bbox` để giao diện cắt ảnh mini `<canvas>` ngay cạnh ô nhập điểm).
  5. `ho_ten`: Dòng họ tên học sinh (`student_name_bbox`).
  6. `lop`: Lớp học (`class_bbox`, tách khối `10`/`11`/`12`).

---

## 2. Các bước cài đặt `PaddleProvider`

1. Copy thư mục trọng số inference đã export vào máy chủ / worker:
   - Detection (PicoDet): `/models/picodet`
   - Recognition (PaddleOCR): `/models/paddle_rec`

2. Tạo file `backend/app/ocr/paddle_provider.py` cài đặt class `PaddleProvider` có phương thức:
   ```python
   def extract(self, image_bytes: bytes, *, hint_name: str | None = None, hint_grade: int | None = None) -> TranscriptResult:
       ...
   ```
   - Bước 1: Dùng `normalize_document_to_jpeg` trong `app/ocr/preprocess.py` để tự xoay EXIF & tách trang PDF.
   - Bước 2: Chạy PicoDet lấy 6 nhóm box -> nắn nghiêng trong `bang_diem` -> gióng hàng bằng `y_overlap` + chia 3 cột `HK1/HK2/CN`.
   - Bước 3: Chạy PaddleOCR trên từng crop, chuẩn hóa điểm (`"8,5" -> 8.5`, `"86" -> 8.6`, giữ `"Đ"/"Đạt"/"CĐ"`), ánh xạ mã môn qua `map_subject_name()` trong `app/ocr/subject_mapping.py`.

3. Đổi biến môi trường trong `.env`:
   ```env
   OCR_PROVIDER=paddle
   OCR_MODEL_VERSION=picodet-6cls-paddle-v1.0
   OCR_DET_MODEL_DIR=/models/picodet
   OCR_REC_MODEL_DIR=/models/paddle_rec
   OCR_DEVICE=gpu
   ```

4. Khởi động lại `worker` và `backend` — `app/ocr/factory.py` sẽ tự động nạp `PaddleProvider`.

---

## 3. Chạy đánh giá thực nghiệm NCKH (`scripts/eval_ocr.py`)

Đặt tập ảnh kiểm thử (`.jpg`/`.png`/`.pdf`) kèm nhãn chuẩn `.json` cùng tên vào thư mục `backend/ocr_test_data/` rồi chạy:

```bash
cd backend
python scripts/eval_ocr.py --test-dir ./ocr_test_data
```

Script sẽ xuất đầy đủ bảng số liệu đưa vào báo cáo NCKH:
- `Precision`, `Recall`, `AP@0.5` cho từng lớp trong **6 lớp** và `mAP@0.5`.
- `Cell Exact Match (%)` (đúng cả vị trí Môn × Học kỳ lẫn giá trị điểm số).
- Độ chính xác nhận diện `Họ tên (%)` và `Lớp (%)`.
- Tốc độ xử lý trung bình (`ms/ảnh`).
- Chỉ số vận hành thực tế **Tỷ lệ sửa tay (`Human Correction Rate %`)** được thống kê trực tiếp trên trang **Tổng quan** của Cổng cán bộ.
