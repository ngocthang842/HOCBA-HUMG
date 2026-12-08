"use client";

import React, { useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";

export default function AssignmentsPage() {
  const [data, setData] = useState<any>({ reviewers: [], overdue_profiles: [] });
  const [slaHours, setSlaHours] = useState(48);
  const [msg, setMsg] = useState("");

  function load() {
    apiFetch("/staff/assignments")
      .then(setData)
      .catch(() => null);
  }

  useEffect(() => {
    load();
  }, []);

  async function runAutoAssign() {
    try {
      const res = await apiFetch("/staff/assignments/auto", {
        method: "POST",
        body: JSON.stringify({ sla_hours: slaHours }),
      });
      setMsg(`Đã tự động chia đều ${res.assigned_count} hồ sơ theo tải hiện tại (SLA ${res.sla_hours}h).`);
      load();
    } catch (e: any) {
      setMsg(e.message);
    }
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-primary-dark">4. Phân công cán bộ & Giám sát SLA</h1>
          <p className="text-xs text-slate-500">Chia tự động round-robin theo tải và phạm vi khoa/ngành</p>
        </div>
        <div className="flex items-center gap-2">
          <span className="text-xs text-slate-600">SLA (giờ):</span>
          <input
            type="number"
            value={slaHours}
            onChange={(e) => setSlaHours(Number(e.target.value))}
            className="w-20 px-2.5 py-1.5 rounded-lg border border-slate-300 text-xs bg-white"
          />
          <button
            onClick={runAutoAssign}
            className="px-4 py-2 rounded-xl bg-primary text-white text-xs font-bold hover:bg-primary-dark"
          >
            Chia tự động (Round-Robin)
          </button>
        </div>
      </div>

      {msg && (
        <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs font-medium">
          {msg}
        </div>
      )}

      <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
        <table className="w-full text-sm">
          <thead>
            <tr className="bg-slate-100 text-left text-xs text-slate-600">
              <th className="py-3 px-4">Cán bộ</th>
              <th className="py-3 px-4">Email</th>
              <th className="py-3 px-4">Phạm vi phụ trách</th>
              <th className="py-3 px-4 text-right">Số hồ sơ đang giao</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {(data.reviewers || []).map((r: any) => (
              <tr key={r.id}>
                <td className="py-3 px-4 font-medium">{r.full_name}</td>
                <td className="py-3 px-4 text-xs text-slate-500">{r.email}</td>
                <td className="py-3 px-4 text-xs">
                  {(r.scopes || []).map((s: any, i: number) => (
                    <span key={i} className="px-2 py-0.5 rounded bg-primary-light text-primary mr-1">
                      {s.type}:{s.value}
                    </span>
                  ))}
                </td>
                <td className="py-3 px-4 text-right font-bold text-primary-dark">{r.assigned_count}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm">
        <h2 className="font-bold text-sm text-red-700 mb-2">
          Cảnh báo hồ sơ quá hạn SLA ({data.overdue_profiles?.length || 0})
        </h2>
        {(data.overdue_profiles || []).length === 0 ? (
          <div className="text-xs text-slate-400">Không có hồ sơ nào vượt thời hạn SLA.</div>
        ) : (
          <div className="space-y-2">
            {data.overdue_profiles.map((p: any) => (
              <div key={p.id} className="text-xs p-2.5 rounded-lg bg-red-50 text-red-800 flex justify-between">
                <span>{p.profile_code} — {p.full_name}</span>
                <span>Hạn: {new Date(p.sla_due_at).toLocaleString("vi-VN")}</span>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
