"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { clearAuthSession, getStoredUser } from "@/lib/api";
import {
  Award,
  Bell,
  Bot,
  Database,
  FileSearch,
  HelpCircle,
  LayoutDashboard,
  ListChecks,
  LogOut,
  Settings,
  ShieldCheck,
  Users,
} from "lucide-react";

const NAV_ITEMS = [
  { href: "/can-bo", label: "1. Tổng quan", icon: LayoutDashboard, roles: ["SUPER_ADMIN", "ADMISSION_MANAGER", "REVIEWER", "SUPPORT"] },
  { href: "/can-bo/hang-doi", label: "2. Hàng đợi duyệt", icon: ListChecks, roles: ["SUPER_ADMIN", "ADMISSION_MANAGER", "REVIEWER"] },
  { href: "/can-bo/ho-so", label: "3. Tất cả hồ sơ", icon: FileSearch, roles: ["SUPER_ADMIN", "ADMISSION_MANAGER", "REVIEWER", "SUPPORT"] },
  { href: "/can-bo/phan-cong", label: "4. Phân công", icon: Users, roles: ["SUPER_ADMIN", "ADMISSION_MANAGER"] },
  { href: "/can-bo/xet-tuyen", label: "5. Xét tuyển & điểm chuẩn", icon: Award, roles: ["SUPER_ADMIN", "ADMISSION_MANAGER"] },
  { href: "/can-bo/trung-tam-du-lieu", label: "6. Trung tâm dữ liệu", icon: Database, roles: ["SUPER_ADMIN", "ADMISSION_MANAGER"] },
  { href: "/can-bo/thong-bao", label: "7. Thông báo", icon: Bell, roles: ["SUPER_ADMIN", "ADMISSION_MANAGER", "SUPPORT"] },
  { href: "/can-bo/ho-tro", label: "8. Hỗ trợ & Kho tri thức", icon: HelpCircle, roles: ["SUPER_ADMIN", "ADMISSION_MANAGER", "SUPPORT"] },
  { href: "/can-bo/tro-ly", label: "9. Trợ lý cán bộ", icon: Bot, roles: ["SUPER_ADMIN", "ADMISSION_MANAGER", "REVIEWER", "SUPPORT"] },
  { href: "/can-bo/nguoi-dung", label: "10. Người dùng & phân quyền", icon: ShieldCheck, roles: ["SUPER_ADMIN", "ADMISSION_MANAGER"] },
  { href: "/can-bo/cau-hinh", label: "11. Nhật ký & cấu hình", icon: Settings, roles: ["SUPER_ADMIN", "ADMISSION_MANAGER", "REVIEWER", "SUPPORT"] },
];

export default function StaffLayout({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const [user, setUser] = useState<any>(null);

  useEffect(() => {
    const u = getStoredUser();
    if (!u || !u.roles?.some((r) => r !== "CANDIDATE")) {
      router.push("/dang-nhap");
      return;
    }
    setUser(u);
  }, [router]);

  if (!user) {
    return <div className="p-10 text-center text-sm text-slate-500">Đang xác thực quyền cán bộ...</div>;
  }

  const visibleItems = NAV_ITEMS.filter((item) =>
    item.roles.some((r) => user.roles.includes(r))
  );

  return (
    <div className="min-h-screen flex bg-surface">
      {/* Sidebar 11 mục */}
      <aside className="w-64 bg-primary-dark text-white flex flex-col shrink-0">
        <div className="p-4 border-b border-white/10 flex items-center gap-3">
          <div className="w-11 h-11 rounded-full bg-white p-1 flex items-center justify-center shrink-0 shadow-sm">
            <img
              src="/assets/humg_logo_mark.png"
              alt="Logo 60 năm MDA"
              className="w-full h-full object-contain"
            />
          </div>
          <div className="min-w-0">
            <div className="font-bold text-sm leading-tight whitespace-nowrap">CỔNG CÁN BỘ MDA</div>
            <div className="text-[11px] text-blue-200 truncate">Tuyển sinh học bạ 2026</div>
          </div>
        </div>

        <nav className="flex-1 p-3 space-y-1 overflow-y-auto">
          {visibleItems.map((item) => {
            const Icon = item.icon;
            const active = pathname === item.href;
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`flex items-center gap-2.5 px-3 py-2.5 rounded-xl text-xs font-medium transition ${
                  active
                    ? "bg-accent text-white font-semibold shadow-sm"
                    : "text-blue-100 hover:bg-white/10"
                }`}
              >
                <Icon className="w-4 h-4 shrink-0" />
                <span>{item.label}</span>
              </Link>
            );
          })}
        </nav>

        <div className="p-3 border-t border-white/10 text-xs space-y-2">
          <div className="px-2">
            <div className="font-semibold truncate">{user.full_name}</div>
            <div className="text-blue-200 text-[11px] truncate">{user.roles.join(", ")}</div>
          </div>
          <div className="flex gap-2">
            <Link
              href="/"
              className="flex-1 text-center py-1.5 rounded-lg bg-white/10 hover:bg-white/20 text-white"
            >
              Trang chủ
            </Link>
            <button
              onClick={() => {
                clearAuthSession();
                router.push("/dang-nhap");
              }}
              className="px-3 py-1.5 rounded-lg bg-red-500/80 hover:bg-red-600 text-white flex items-center gap-1"
            >
              <LogOut className="w-3.5 h-3.5" /> Thoát
            </button>
          </div>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 overflow-x-hidden p-6">{children}</div>
    </div>
  );
}
