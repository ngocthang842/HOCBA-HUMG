"use client";

import React, { useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";
import { Search } from "lucide-react";

interface MajorItem {
  stt: number;
  code: string;
  name: string;
  faculty_name: string;
  combos: string[];
  combo_details: Record<string, string>;
  benchmark: number;
  note: string;
}

export default function DiemChuanPage() {
  const [query, setQuery] = useState("");
  const [items, setItems] = useState<MajorItem[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const timer = setTimeout(() => {
      setLoading(true);
      apiFetch(`/public/majors?q=${encodeURIComponent(query)}`)
        .then((res) => setItems(res.items || []))
        .catch(() => setItems([]))
        .finally(() => setLoading(false));
    }, 200);
    return () => clearTimeout(timer);
  }, [query]);

  return (
    <div className="max-w-7xl mx-auto px-4 py-8">
      <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-6">
        <h1 className="text-xl md:text-2xl font-bold text-primary-dark">
          Điểm chuẩn theo phương thức Điểm học bạ năm 2026
        </h1>
        <p className="text-sm text-slate-600 mt-1">
          Danh mục 45 ngành đào tạo Trường Đại học Mỏ - Địa chất (mã trường MDA). Rê chuột vào mã tổ hợp để xem chi tiết 3 môn xét tuyển.
        </p>

        <div className="mt-5">
          <label className="block text-sm font-medium text-slate-700 mb-1.5">
            Nhập tên/mã ngành bạn muốn tìm kiếm:
          </label>
          <div className="relative max-w-xl">
            <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-3" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Ví dụ: Công nghệ thông tin, 7480201, Dầu khí, Kinh doanh..."
              className="w-full pl-10 pr-4 py-2.5 rounded-xl border border-slate-300 text-sm focus:outline-none focus:border-primary focus:ring-2 focus:ring-primary/20"
            />
          </div>
        </div>

        {/* Desktop Table */}
        <div className="hidden md:block mt-6 overflow-x-auto">
          <table className="w-full text-sm border-collapse">
            <thead>
              <tr className="bg-primary text-white text-left">
                <th className="py-3 px-3 rounded-tl-xl w-14">STT</th>
                <th className="py-3 px-3 w-32">Mã ngành</th>
                <th className="py-3 px-3">Tên ngành</th>
                <th className="py-3 px-3">Tổ hợp môn</th>
                <th className="py-3 px-3 w-32 text-right">Điểm chuẩn</th>
                <th className="py-3 px-3 rounded-tr-xl w-44">Ghi chú</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200">
              {loading ? (
                <tr>
                  <td colSpan={6} className="py-8 text-center text-slate-500">
                    Đang tải danh mục ngành...
                  </td>
                </tr>
              ) : items.length === 0 ? (
                <tr>
                  <td colSpan={6} className="py-8 text-center text-slate-500">
                    Không tìm thấy ngành phù hợp với từ khóa.
                  </td>
                </tr>
              ) : (
                items.map((m) => (
                  <tr key={m.code} className="hover:bg-slate-50 transition">
                    <td className="py-3 px-3 text-slate-500">{m.stt}</td>
                    <td className="py-3 px-3 font-mono font-semibold text-primary-dark">
                      {m.code}
                    </td>
                    <td className="py-3 px-3 font-medium text-slate-900">{m.name}</td>
                    <td className="py-3 px-3">
                      <div className="flex flex-wrap gap-1.5">
                        {m.combos.map((c) => (
                          <span
                            key={c}
                            title={`${c}: ${m.combo_details?.[c] || c}`}
                            className="group relative cursor-help px-2 py-0.5 rounded bg-primary-light text-primary font-medium text-xs border border-blue-200"
                          >
                            {c}
                            <span className="pointer-events-none opacity-0 group-hover:opacity-100 transition bg-slate-900 text-white text-[11px] px-2.5 py-1 rounded shadow-lg absolute bottom-full left-1/2 -translate-x-1/2 mb-1.5 whitespace-nowrap z-20">
                              {c}: {m.combo_details?.[c] || c}
                            </span>
                          </span>
                        ))}
                      </div>
                    </td>
                    <td className="py-3 px-3 text-right font-bold text-accent-dark">
                      {m.benchmark.toFixed(2)}
                    </td>
                    <td className="py-3 px-3 text-xs text-slate-500">{m.note || "—"}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        {/* Mobile Cards */}
        <div className="md:hidden mt-5 space-y-3">
          {items.map((m) => (
            <div key={m.code} className="p-4 rounded-xl border border-slate-200 bg-slate-50/50 space-y-2">
              <div className="flex justify-between items-start gap-2">
                <div>
                  <span className="text-xs font-mono bg-primary text-white px-2 py-0.5 rounded">
                    {m.code}
                  </span>
                  <h3 className="font-bold text-slate-900 mt-1">{m.name}</h3>
                </div>
                <div className="text-right">
                  <div className="text-[11px] text-slate-500">Điểm chuẩn</div>
                  <div className="text-lg font-bold text-accent-dark">{m.benchmark.toFixed(2)}</div>
                </div>
              </div>
              <div className="flex flex-wrap gap-1">
                {m.combos.map((c) => (
                  <span
                    key={c}
                    title={`${c}: ${m.combo_details?.[c] || c}`}
                    className="text-xs px-2 py-0.5 rounded bg-primary-light text-primary font-medium"
                  >
                    {c}
                  </span>
                ))}
              </div>
              {m.note && <div className="text-xs text-slate-500">{m.note}</div>}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
