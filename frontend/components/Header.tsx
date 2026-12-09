"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { clearAuthSession, getStoredUser } from "@/lib/api";
import { LogOut, UserCheck } from "lucide-react";

export function Header() {
  const pathname = usePathname();
  const router = useRouter();
  const [user, setUser] = useState<{ full_name: string; roles: string[] } | null>(null);

  useEffect(() => {
    setUser(getStoredUser());
  }, [pathname]);

  const isStaffPortal = pathname?.startsWith("/can-bo");
  if (isStaffPortal) return null;

  const isStaffUser = user?.roles?.some((r) => r !== "CANDIDATE");

  return (
    <header className="bg-white border-b border-slate-200 sticky top-0 z-40 shadow-sm">
      <div className="bg-primary-dark text-white text-xs py-1.5 px-4">
        <div className="max-w-7xl mx-auto flex flex-wrap justify-between items-center gap-2">
          <span className="font-medium tracking-wide">
            Mã trường: <strong className="text-accent">MDA</strong> — Đoàn kết - Liêm chính - Trách nhiệm - Sáng tạo - Chất lượng
          </span>
          <span>Cổng xét tuyển học bạ trực tuyến năm 2026</span>
        </div>
      </div>

      <div className="max-w-7xl mx-auto px-4 py-3 flex flex-wrap items-center justify-between gap-4">
        <Link href="/" className="flex items-center gap-3">
          <img
            src="/assets/humg_logo_mark.png"
            alt="Logo 60 năm Trường Đại học Mỏ - Địa chất"
            className="h-12 w-12 rounded-full bg-white border border-blue-100 p-0.5 object-contain shadow-sm shrink-0"
          />
          <div>
            <div className="text-primary-dark font-bold text-base md:text-lg leading-tight uppercase">
              TRƯỜNG ĐẠI HỌC MỎ - ĐỊA CHẤT
            </div>
            <div className="text-xs text-slate-600">
              Cổng đăng ký xét tuyển học bạ THPT (1966 – 2026)
            </div>
          </div>
        </Link>

        <nav className="flex flex-wrap items-center gap-1 md:gap-3 text-sm font-medium">
          <Link
            href="/diem-chuan"
            className={`px-3 py-1.5 rounded-lg transition ${
              pathname === "/diem-chuan" ? "bg-primary-light text-primary font-semibold" : "text-slate-700 hover:bg-slate-100"
            }`}
          >
            Tra cứu điểm chuẩn
          </Link>
          <Link
            href="/tinh-diem"
            className={`px-3 py-1.5 rounded-lg transition ${
              pathname === "/tinh-diem" ? "bg-primary-light text-primary font-semibold" : "text-slate-700 hover:bg-slate-100"
            }`}
          >
            Tính điểm thử
          </Link>
          <Link
            href="/huong-dan"
            className={`px-3 py-1.5 rounded-lg transition ${
              pathname === "/huong-dan" ? "bg-primary-light text-primary font-semibold" : "text-slate-700 hover:bg-slate-100"
            }`}
          >
            Hướng dẫn đăng ký
          </Link>

          {user ? (
            <div className="flex items-center gap-2 ml-2">
              <Link
                href={isStaffUser ? "/can-bo" : "/thi-sinh/ho-so"}
                className="inline-flex items-center gap-1.5 bg-primary text-white px-3.5 py-1.5 rounded-lg hover:bg-primary-dark transition"
              >
                <UserCheck className="w-4 h-4" />
                {isStaffUser ? "Cổng cán bộ" : "Hồ sơ của tôi"}
              </Link>
              {!isStaffUser && (
                <Link
                  href="/thi-sinh/dang-ky"
                  className="bg-accent text-white px-3 py-1.5 rounded-lg hover:bg-accent-dark transition"
                >
                  Đăng ký xét tuyển
                </Link>
              )}
              <button
                onClick={() => {
                  clearAuthSession();
                  setUser(null);
                  router.push("/");
                }}
                className="p-1.5 text-slate-500 hover:text-red-600 rounded-lg hover:bg-slate-100"
                title="Đăng xuất"
              >
                <LogOut className="w-4 h-4" />
              </button>
            </div>
          ) : (
            <div className="flex items-center gap-2 ml-2">
              <Link
                href="/dang-nhap"
                className="px-3.5 py-1.5 rounded-lg border border-primary text-primary hover:bg-primary-light transition"
              >
                Đăng nhập
              </Link>
              <Link
                href="/thi-sinh/dang-ky"
                className="px-3.5 py-1.5 rounded-lg bg-accent text-white font-semibold hover:bg-accent-dark transition shadow-sm"
              >
                Đăng ký xét tuyển
              </Link>
            </div>
          )}
        </nav>
      </div>
    </header>
  );
}
