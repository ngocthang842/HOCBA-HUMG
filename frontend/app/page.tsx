"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { apiFetch } from "@/lib/api";
import { BookOpen, Calculator, CheckCircle2, ClipboardEdit, Search } from "lucide-react";

export default function HomePage() {
  const [round, setRound] = useState<any>(null);

  useEffect(() => {
    apiFetch("/public/rounds/current")
      .then(setRound)
      .catch(() => null);
  }, []);

  return (
    <div className="pb-16">
      {/* Banner 60 năm MDA */}
      <section className="relative bg-primary-dark text-white overflow-hidden">
        <div className="max-w-7xl mx-auto px-4 py-8 md:py-12 grid md:grid-cols-12 gap-8 items-center">
          <div className="md:col-span-7 space-y-4">
            <div className="inline-flex items-center gap-2 bg-white/10 border border-white/20 px-3 py-1 rounded-full text-xs font-medium text-amber-300">
              <span>Kỷ niệm 60 năm thành lập (1966 – 2026) • Mã trường: MDA</span>
            </div>
            <h1 className="text-2xl md:text-4xl font-bold leading-tight">
              Cổng Xét Tuyển Học Bạ THPT Năm 2026
              <span className="block text-accent mt-1">Trường Đại học Mỏ - Địa chất</span>
            </h1>
            <p className="text-blue-100 text-sm md:text-base max-w-2xl">
              Nộp hồ sơ trực tuyến nhanh chóng chỉ với 5 bước: Tải ảnh học bạ 3 năm để hệ thống tự điền điểm, tự động tính điểm tổ hợp tối ưu cho 45 ngành đào tạo và theo dõi kết quả trực tiếp.
            </p>

            {round && (
              <div className="bg-white/10 backdrop-blur-sm border border-white/15 rounded-xl p-3.5 text-sm inline-block">
                <div className="font-semibold text-white">
                  Đang mở: <span className="text-amber-300">{round.name}</span>
                </div>
                <div className="text-xs text-blue-100 mt-0.5">
                  Thời gian nhận hồ sơ:{" "}
                  {new Date(round.start_at).toLocaleDateString("vi-VN")} –{" "}
                  {new Date(round.end_at).toLocaleDateString("vi-VN")}
                </div>
              </div>
            )}

            {/* 3 nút hành động lớn */}
            <div className="pt-2 flex flex-wrap gap-3">
              <Link
                href="/thi-sinh/dang-ky"
                className="inline-flex items-center gap-2 bg-accent hover:bg-accent-dark text-white font-semibold px-6 py-3.5 rounded-xl shadow-lg transition"
              >
                <ClipboardEdit className="w-5 h-5" />
                Đăng ký xét tuyển
              </Link>
              <Link
                href="/diem-chuan"
                className="inline-flex items-center gap-2 bg-white text-primary-dark hover:bg-blue-50 font-semibold px-5 py-3.5 rounded-xl shadow transition"
              >
                <Search className="w-5 h-5 text-primary" />
                Tra cứu điểm chuẩn
              </Link>
              <Link
                href="/huong-dan"
                className="inline-flex items-center gap-2 bg-primary hover:bg-blue-700 border border-white/25 text-white font-semibold px-5 py-3.5 rounded-xl transition"
              >
                <BookOpen className="w-5 h-5" />
                Hướng dẫn đăng ký
              </Link>
            </div>
          </div>

          <div className="md:col-span-5">
            <div className="rounded-2xl overflow-hidden shadow-2xl border-2 border-white/20 bg-white">
              <img
                src="/assets/humg_60nam_banner.jpg"
                alt="Trường Đại học Mỏ - Địa chất 60 năm"
                className="w-full h-auto object-cover"
              />
            </div>
          </div>
        </div>
      </section>

      {/* Tiện ích & Điều kiện */}
      <section className="max-w-7xl mx-auto px-4 mt-10 grid md:grid-cols-3 gap-6">
        <div className="bg-white rounded-2xl p-6 border border-slate-200 shadow-sm">
          <div className="w-10 h-10 rounded-xl bg-primary-light text-primary flex items-center justify-center mb-4">
            <CheckCircle2 className="w-6 h-6" />
          </div>
          <h2 className="font-bold text-lg text-slate-900">Điều kiện đăng ký</h2>
          <p className="text-sm text-slate-600 mt-2 leading-relaxed">
            Tổng điểm trung bình cả năm lớp 10, 11, 12 của 3 môn trong tổ hợp đạt từ{" "}
            <strong className="text-primary">18,00 điểm</strong> trở lên và hạnh kiểm 3 năm đạt từ{" "}
            <strong className="text-primary">Khá</strong> trở lên.
          </p>
        </div>

        <div className="bg-white rounded-2xl p-6 border border-slate-200 shadow-sm">
          <div className="w-10 h-10 rounded-xl bg-amber-50 text-accent flex items-center justify-center mb-4">
            <Calculator className="w-6 h-6" />
          </div>
          <h2 className="font-bold text-lg text-slate-900">Công cụ tính điểm thử</h2>
          <p className="text-sm text-slate-600 mt-2 leading-relaxed">
            Nhập điểm học bạ 3 năm để xem ngay điểm tất cả tổ hợp, mức cộng ưu tiên giảm dần và gợi ý các ngành phù hợp mà không cần đăng nhập.
          </p>
          <Link
            href="/tinh-diem"
            className="inline-block mt-3 text-sm font-semibold text-primary hover:underline"
          >
            Mở công cụ tính điểm thử →
          </Link>
        </div>

        <div className="bg-white rounded-2xl p-6 border border-slate-200 shadow-sm">
          <div className="w-10 h-10 rounded-xl bg-emerald-50 text-emerald-600 flex items-center justify-center mb-4">
            <BookOpen className="w-6 h-6" />
          </div>
          <h2 className="font-bold text-lg text-slate-900">Lưu ý Cổng Bộ GD&ĐT</h2>
          <p className="text-sm text-slate-600 mt-2 leading-relaxed">
            Sau khi nộp hồ sơ trên cổng của trường, thí sinh <strong>bắt buộc</strong> đăng ký nguyện vọng trên Cổng tuyển sinh của Bộ GD&ĐT với mã trường{" "}
            <strong className="text-primary-dark">MDA</strong>.
          </p>
        </div>
      </section>
    </div>
  );
}
