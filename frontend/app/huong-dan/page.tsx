import React from "react";
import Link from "next/link";
import { AlertTriangle, CheckCircle2 } from "lucide-react";

const STEPS = [
  {
    num: 1,
    title: "Tạo tài khoản & Khai báo thông tin cá nhân",
    desc: "Đăng ký tài khoản bằng Email, Số điện thoại hoặc Google. Điền chính xác Họ tên, số CCCD, địa chỉ thường trú, chọn Trường THPT theo học lớp 10, 11, 12 để hệ thống tự động xác định Khu vực ưu tiên và khai báo Hạnh kiểm 3 năm.",
  },
  {
    num: 2,
    title: "Tải ảnh học bạ Lớp 10, 11, 12 & Kiểm tra điểm",
    desc: "Chụp rõ nét trang bảng điểm cả năm của từng lớp (hỗ trợ ảnh JPG, PNG, WebP hoặc tệp PDF tối đa 10MB). Hệ thống sẽ tự điền điểm và cắt sẵn ô ảnh nhỏ từ học bạ ngay cạnh từng ô điểm để bạn đối chiếu nhanh và chỉnh sửa nếu cần.",
  },
  {
    num: 3,
    title: "Chọn ngành & Tổ hợp xét tuyển",
    desc: "Chọn các nguyện vọng từ 45 ngành đào tạo của trường. Với mỗi ngành, hệ thống tự động gợi ý tổ hợp môn có tổng điểm cao nhất của bạn và so sánh với điểm chuẩn tham khảo.",
  },
  {
    num: 4,
    title: "Tải minh chứng ưu tiên (nếu có)",
    desc: "Đính kèm giấy chứng nhận đối tượng ưu tiên hoặc minh chứng khu vực ưu tiên (không bắt buộc nếu thí sinh không thuộc diện ưu tiên đặc biệt).",
  },
  {
    num: 5,
    title: "Xem lại, Cam kết & Nộp hồ sơ",
    desc: "Kiểm tra lại toàn bộ thông tin, xác nhận cam đoan và bấm Nộp hồ sơ để nhận Mã hồ sơ định danh (dạng MDA26-000123). Theo dõi tiến độ duyệt trực tiếp tại mục Hồ sơ của tôi.",
  },
];

export default function HuongDanPage() {
  return (
    <div className="max-w-4xl mx-auto px-4 py-8 space-y-6">
      <div className="bg-white rounded-2xl border border-slate-200 p-6 md:p-8 shadow-sm">
        <h1 className="text-2xl font-bold text-primary-dark">
          Hướng dẫn đăng ký xét tuyển học bạ năm 2026
        </h1>
        <p className="text-sm text-slate-600 mt-1">
          Trường Đại học Mỏ - Địa chất (Mã trường: <strong>MDA</strong>)
        </p>

        {/* Điều kiện xét tuyển */}
        <div className="mt-6 p-4 rounded-xl bg-primary-light border border-blue-200 flex gap-3">
          <CheckCircle2 className="w-5 h-5 text-primary shrink-0 mt-0.5" />
          <div className="text-sm text-slate-800 space-y-1">
            <div className="font-bold text-primary-dark">Điều kiện nhận hồ sơ xét tuyển học bạ:</div>
            <ul className="list-disc list-inside space-y-0.5">
              <li>
                Tổng điểm trung bình cả năm lớp 10, 11, 12 của 3 môn trong tổ hợp xét tuyển đạt từ{" "}
                <strong>18,00 điểm</strong> trở lên (thang điểm 30, chưa cộng điểm ưu tiên).
              </li>
              <li>
                Hạnh kiểm (kết quả rèn luyện) cả năm lớp 10, 11, 12 đạt từ loại <strong>Khá</strong> trở lên.
              </li>
            </ul>
          </div>
        </div>

        {/* 5 bước trên cổng trường */}
        <div className="mt-6 space-y-4">
          {STEPS.map((s) => (
            <div key={s.num} className="flex gap-4 p-4 rounded-xl border border-slate-200 bg-slate-50/60">
              <div className="w-9 h-9 rounded-full bg-primary text-white font-bold flex items-center justify-center shrink-0">
                {s.num}
              </div>
              <div>
                <h2 className="font-bold text-slate-900">{s.title}</h2>
                <p className="text-sm text-slate-600 mt-1 leading-relaxed">{s.desc}</p>
              </div>
            </div>
          ))}
        </div>

        {/* Bước bắt buộc trên Cổng Bộ GD&ĐT */}
        <div className="mt-6 p-5 rounded-xl bg-amber-50 border-2 border-accent flex gap-3.5">
          <AlertTriangle className="w-6 h-6 text-accent-dark shrink-0 mt-0.5" />
          <div className="text-sm text-slate-800 space-y-1.5">
            <div className="font-bold text-accent-dark text-base">
              Bước bắt buộc: Đăng ký nguyện vọng trên Cổng Bộ GD&ĐT
            </div>
            <p className="leading-relaxed">
              Hồ sơ trên cổng của Trường dùng để sơ tuyển điều kiện và tính điểm học bạ. Để được công nhận trúng tuyển chính thức, thí sinh{" "}
              <strong>BẮT BUỘC</strong> phải đăng ký nguyện vọng trên Hệ thống hỗ trợ tuyển sinh chung của Bộ GD&ĐT (
              <span className="font-mono text-xs">thisinh.thitotnghiepthpt.edu.vn</span>), chọn đúng mã trường{" "}
              <strong className="text-primary-dark">MDA</strong> và mã ngành đăng ký trong thời gian Bộ quy định.
            </p>
          </div>
        </div>

        <div className="mt-6 flex gap-3">
          <Link
            href="/thi-sinh/dang-ky"
            className="bg-accent hover:bg-accent-dark text-white font-semibold px-6 py-3 rounded-xl transition"
          >
            Bắt đầu đăng ký ngay
          </Link>
          <Link
            href="/tinh-diem"
            className="border border-primary text-primary hover:bg-primary-light font-semibold px-5 py-3 rounded-xl transition"
          >
            Tính điểm thử trước
          </Link>
        </div>
      </div>
    </div>
  );
}
