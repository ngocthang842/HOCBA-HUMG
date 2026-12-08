"use client";

import React, { useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

export default function StaffOverviewPage() {
  const [data, setData] = useState<any>(null);

  useEffect(() => {
    apiFetch("/staff/overview")
      .then(setData)
      .catch(() => null);
  }, []);

  if (!data) {
    return <div className="text-sm text-slate-500">Đang tải số liệu tổng quan...</div>;
  }

  const st = data.by_status || {};
  const pending = (st.SUBMITTED || 0) + (st.REVIEWING || 0);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-primary-dark">1. Tổng quan tuyển sinh học bạ</h1>
        <p className="text-xs text-slate-500 mt-0.5">
          Thống kê thời gian thực & Materialized View đợt tuyển sinh hiện hành
        </p>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-2 md:grid-cols-6 gap-4">
        <div className="bg-white p-4 rounded-2xl border border-slate-200 shadow-sm">
          <div className="text-xs text-slate-500">Tổng hồ sơ</div>
          <div className="text-2xl font-bold text-primary-dark mt-1">{data.total_profiles}</div>
        </div>
        <div className="bg-white p-4 rounded-2xl border border-slate-200 shadow-sm">
          <div className="text-xs text-slate-500">Chờ / Đang duyệt</div>
          <div className="text-2xl font-bold text-blue-600 mt-1">{pending}</div>
        </div>
        <div className="bg-white p-4 rounded-2xl border border-slate-200 shadow-sm">
          <div className="text-xs text-slate-500">Đã duyệt</div>
          <div className="text-2xl font-bold text-emerald-600 mt-1">{st.APPROVED || 0}</div>
        </div>
        <div className="bg-white p-4 rounded-2xl border border-slate-200 shadow-sm">
          <div className="text-xs text-slate-500">Yêu cầu bổ sung</div>
          <div className="text-2xl font-bold text-amber-600 mt-1">{st.NEED_UPDATE || 0}</div>
        </div>
        <div className="bg-white p-4 rounded-2xl border border-slate-200 shadow-sm">
          <div className="text-xs text-slate-500">Cảnh báo Đỏ / Vàng</div>
          <div className="text-2xl font-bold mt-1">
            <span className="text-red-600">{data.red_alerts}</span>
            <span className="text-slate-300 mx-1">/</span>
            <span className="text-amber-500">{data.yellow_alerts}</span>
          </div>
        </div>
        <div className="bg-white p-4 rounded-2xl border border-slate-200 shadow-sm">
          <div className="text-xs text-slate-500">Tỷ lệ sửa tay (%)</div>
          <div className="text-2xl font-bold text-accent-dark mt-1">
            {data.human_correction_rate ?? 0}%
          </div>
          <div className="text-[10px] text-slate-400">
            {data.edited_cells || 0}/{data.total_extracted_cells || 0} ô điểm
          </div>
        </div>
      </div>

      {/* Charts */}
      <div className="grid lg:grid-cols-2 gap-6">
        <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm">
          <h2 className="font-bold text-sm text-primary-dark mb-4">Hồ sơ nộp theo ngày</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.daily_submissions || []}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="count" fill="#1E4FA3" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm">
          <h2 className="font-bold text-sm text-primary-dark mb-4">Top ngành theo Nguyện vọng 1</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.top_nv1_majors || []} layout="vertical">
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis type="number" allowDecimals={false} tick={{ fontSize: 11 }} />
                <YAxis dataKey="major_code" type="category" width={85} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="count" fill="#F08A24" radius={[0, 6, 6, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Tiến độ cán bộ */}
      <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-sm">
        <h2 className="font-bold text-sm text-primary-dark mb-3">Tiến độ xét duyệt từng cán bộ</h2>
        <table className="w-full text-sm">
          <thead>
            <tr className="bg-slate-100 text-left text-xs text-slate-600">
              <th className="py-2.5 px-3">Cán bộ</th>
              <th className="py-2.5 px-3 text-right">Đã duyệt</th>
              <th className="py-2.5 px-3 text-right">Yêu cầu bổ sung</th>
              <th className="py-2.5 px-3 text-right">Đề xuất / Từ chối</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {(data.reviewer_progress || []).length === 0 ? (
              <tr>
                <td colSpan={4} className="py-4 text-center text-xs text-slate-400">
                  Chưa có lượt thao tác duyệt nào được ghi nhận.
                </td>
              </tr>
            ) : (
              data.reviewer_progress.map((r: any) => (
                <tr key={r.name}>
                  <td className="py-2.5 px-3 font-medium">{r.name}</td>
                  <td className="py-2.5 px-3 text-right text-emerald-700 font-semibold">{r.approved}</td>
                  <td className="py-2.5 px-3 text-right text-amber-600 font-semibold">{r.need_update}</td>
                  <td className="py-2.5 px-3 text-right text-red-600 font-semibold">{r.rejected}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
