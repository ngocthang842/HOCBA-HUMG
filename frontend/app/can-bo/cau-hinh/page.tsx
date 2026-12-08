"use client";

import React, { useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";

export default function AuditAndConfigPage() {
  const [logs, setLogs] = useState<any[]>([]);
  const [actionFilter, setActionFilter] = useState("");
  const [config, setConfig] = useState<any>(null);
  const [msg, setMsg] = useState("");

  useEffect(() => {
    apiFetch(`/staff/audit-logs?action=${encodeURIComponent(actionFilter)}`)
      .then((res) => setLogs(res.items || []))
      .catch(() => null);
    apiFetch("/staff/config")
      .then(setConfig)
      .catch(() => null);
  }, [actionFilter]);

  async function saveConfig() {
    if (!config) return;
    try {
      await apiFetch("/staff/config", {
        method: "PUT",
        body: JSON.stringify({
          alert_thresholds: config.alert_thresholds,
          ai_advanced_enabled: config.ai_advanced_enabled,
        }),
      });
      setMsg("Đã lưu cấu hình ngưỡng cảnh báo & hệ thống.");
    } catch (e: any) {
      setMsg(e.message);
    }
  }

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold text-primary-dark">11. Nhật ký thao tác & Cấu hình hệ thống</h1>

      {msg && (
        <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs font-medium">
          {msg}
        </div>
      )}

      {config && (
        <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm space-y-4">
          <div className="flex flex-wrap justify-between items-center gap-3">
            <div>
              <h2 className="font-bold text-sm text-primary-dark">Cấu hình Plug-in đọc học bạ & Ngưỡng cảnh báo</h2>
              <p className="text-xs text-slate-500">
                Provider đang chạy: <code className="font-bold text-primary">{config.ocr_provider}</code> • Phiên bản:{" "}
                <code className="font-bold">{config.ocr_model_version}</code>
              </p>
            </div>
            <button
              onClick={saveConfig}
              className="px-4 py-2 rounded-xl bg-primary text-white text-xs font-bold"
            >
              Lưu cấu hình
            </button>
          </div>

          <div className="grid grid-cols-2 md:grid-cols-4 gap-4 text-xs">
            <div>
              <label className="block text-slate-600 mb-1">Độ giống Họ tên tối thiểu (%)</label>
              <input
                type="number"
                value={config.alert_thresholds?.name_similarity_min ?? 85}
                onChange={(e) =>
                  setConfig((p: any) => ({
                    ...p,
                    alert_thresholds: { ...p.alert_thresholds, name_similarity_min: Number(e.target.value) },
                  }))
                }
                className="w-full px-3 py-1.5 rounded-lg border"
              />
            </div>
            <div>
              <label className="block text-slate-600 mb-1">Ngưỡng độ tin cậy ô điểm</label>
              <input
                type="number"
                step="0.05"
                value={config.alert_thresholds?.low_confidence_threshold ?? 0.8}
                onChange={(e) =>
                  setConfig((p: any) => ({
                    ...p,
                    alert_thresholds: { ...p.alert_thresholds, low_confidence_threshold: Number(e.target.value) },
                  }))
                }
                className="w-full px-3 py-1.5 rounded-lg border"
              />
            </div>
            <div>
              <label className="block text-slate-600 mb-1">Ngưỡng lệch công thức CN</label>
              <input
                type="number"
                step="0.01"
                value={config.alert_thresholds?.formula_diff_max ?? 0.16}
                onChange={(e) =>
                  setConfig((p: any) => ({
                    ...p,
                    alert_thresholds: { ...p.alert_thresholds, formula_diff_max: Number(e.target.value) },
                  }))
                }
                className="w-full px-3 py-1.5 rounded-lg border"
              />
            </div>
            <div className="flex items-center gap-2 pt-5">
              <input
                type="checkbox"
                checked={Boolean(config.ai_advanced_enabled)}
                onChange={(e) => setConfig((p: any) => ({ ...p, ai_advanced_enabled: e.target.checked }))}
                className="w-4 h-4"
              />
              <span className="font-semibold text-slate-700">Bật AI nâng cao cho cán bộ</span>
            </div>
          </div>
        </div>
      )}

      {/* Nhật ký Audit Logs */}
      <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm space-y-3">
        <div className="flex flex-wrap justify-between items-center gap-2">
          <h2 className="font-bold text-sm text-primary-dark">Nhật ký thao tác bảo mật (Audit Logs)</h2>
          <input
            value={actionFilter}
            onChange={(e) => setActionFilter(e.target.value)}
            placeholder="Lọc theo hành động (LOGIN, CLAIM_PROFILE, SUBMIT...)"
            className="px-3 py-1.5 rounded-xl border text-xs w-72"
          />
        </div>
        <div className="max-h-96 overflow-y-auto">
          <table className="w-full text-xs">
            <thead>
              <tr className="bg-slate-100 text-left">
                <th className="py-2 px-3">Thời gian</th>
                <th className="py-2 px-3">Người thực hiện</th>
                <th className="py-2 px-3">Hành động</th>
                <th className="py-2 px-3">Đối tượng</th>
                <th className="py-2 px-3">IP</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {logs.map((l) => (
                <tr key={l.id}>
                  <td className="py-2 px-3 text-slate-500">
                    {new Date(l.created_at).toLocaleString("vi-VN")}
                  </td>
                  <td className="py-2 px-3 font-medium">{l.actor_email || "Hệ thống"}</td>
                  <td className="py-2 px-3 font-mono font-bold text-primary-dark">{l.action}</td>
                  <td className="py-2 px-3">
                    {l.resource_type}:{l.resource_id}
                  </td>
                  <td className="py-2 px-3 text-slate-400">{l.ip}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
