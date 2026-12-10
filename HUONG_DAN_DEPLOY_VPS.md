# Hướng dẫn kéo code về Laptop & Deploy lên VPS 58k (nối thẳng với Vercel)

Bản chính thức trên nhánh **`main`** đã gộp đầy đủ code của cả 3 nhánh (`thang/ocr-hau-xuly` + `nhom/rag-chatbot` + `nhom/giao-dien-backend`), gồm:
- Pipeline 3 model OCR + sửa nhận diện môn 2 dòng KTPL + nới crop Lớp/Họ tên + chặn chọn/nộp tổ hợp thiếu môn.
- Bộ FAQ Chatbot mở rộng (tự nhiên & không dấu).
- Phân quyền 4 vai trò RBAC gọn gàng (`SUPER_ADMIN`, `REVIEWER`, `SUPPORT`, `CANDIDATE`).

---

## Phần A — Kéo code mới nhất về máy Laptop (nếu muốn giữ code ở Laptop)
Mở **PowerShell** hoặc **CMD** trên Laptop:
```powershell
# Nếu Laptop chưa có thư mục HOCBA-HUMG:
git clone https://github.com/ngocthang842/HOCBA-HUMG.git
cd HOCBA-HUMG

# Nếu Laptop đã có sẵn thư mục HOCBA-HUMG:
git checkout main
git pull origin main
```

---

## Phần B — Đưa Backend lên VPS Ubuntu 58k (1 vCPU · 2 GB RAM) chạy 24/7

> **Mẹo hay:** Bạn **không cần mua tên miền**. Frontend trên Vercel chạy qua Proxy nội bộ (`BACKEND_INTERNAL_URL`), nên VPS chỉ cần chạy trên cổng `8000` (`http://IP_VPS:8000`), còn người dùng & Ban Giám Khảo vẫn truy cập `https://humg-xet-tuyen-hocba.vercel.app` (HTTPS chuẩn, không lỗi CORS, không lỗi cắt ảnh).

### Bước 1: Mở SSH vào VPS từ Laptop
Trên PowerShell ở Laptop, gõ (thay `IP_VPS` bằng IP nhà cung cấp gửi cho bạn, chọn hệ điều hành **Ubuntu 22.04 LTS**):
```powershell
ssh root@IP_VPS
```

### Bước 2: Kéo code nhánh `main` về VPS và chạy 1 lệnh cài tự động
Copy nguyên 3 dòng này dán vào màn hình SSH của VPS:
```bash
git clone https://github.com/ngocthang842/HOCBA-HUMG.git
cd HOCBA-HUMG
bash deploy_vps_ubuntu.sh
```
Script sẽ tự động:
1. Tạo **2 GB Swap** chống tràn RAM trên gói 58k.
2. Cài Python, OpenCV/PaddleOCR system libs và `backend/.venv`.
3. Nạp sẵn **45 ngành HUMG + 28 FAQ + 4 vai trò + 13 hồ sơ từ 25 ảnh học bạ thật**.
4. Bật service chạy ngầm **24/7** (`hocba-backend`, 1 worker, tự bật lại khi VPS khởi động lại) và in ra link dạng:
   `http://IP_VPS:8000`

### Bước 3: Trỏ Vercel sang Backend VPS mới (20 giây)
1. Vào trang quản trị dự án trên **Vercel** → **Settings** → **Environment Variables**.
2. Tạo hoặc sửa biến:
   - **Name:** `BACKEND_INTERNAL_URL`
   - **Value:** `http://IP_VPS:8000` *(thay đúng IP VPS vừa in ở Bước 2, không có dấu `/` ở cuối)*
3. Sang tab **Deployments** → bấm `...` ở bản mới nhất → **Redeploy** *(hoặc trên Laptop chạy `Day_GiaoDien_Len_Vercel.bat` để đẩy luôn giao diện mới nhất từ `main` lên Vercel)*.

---

## Các lệnh kiểm tra nhanh trên VPS khi cần
- Xem trạng thái Backend: `sudo systemctl status hocba-backend`
- Xem log realtime lúc Ban Giám Khảo test: `sudo journalctl -u hocba-backend -f`
- Cập nhật code mới nhất từ `main` về VPS về sau:
  ```bash
  cd ~/HOCBA-HUMG && git pull origin main && sudo systemctl restart hocba-backend
  ```
