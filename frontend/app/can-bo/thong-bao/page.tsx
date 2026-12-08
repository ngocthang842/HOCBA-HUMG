"use client";

import React, { useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";

export default function NotificationsPage() {
  const [data, setData] = useState<any>({ templates: [], logs: [] });
  const [tplCode, setTplCode] = useState("NEED_UPDATE");
  const [statusFilter, setStatusFilter] = useState("NEED_UPDATE");
  const [customReason, setCustomReason] = useState("");
  const [msg, setMsg] = useState("");

  function load() {
    apiFetch("/staff/notifications")
      .then(setData)
      .catch(() => null);
  }

  useEffect(() => {
    load();
  }, []);

  async function sendBatch() {
    try {
      const res = await apiFetch("/staff/notifications/send-batch", {
        method: "POST",
        body: JSON.stringify({
          template_code: tplCode,
          status_filter: statusFilter,
          custom_reason: customReason,
        }),
      });
      setMsg(`Đã gửi thông báo hàng loạt tới ${res.sent_count} thí sinh.`);
      load();
    } catch (e: any) {
      setMsg(e.message);
    }
  }

  return (
    <div className="space-y-5">
      <h1 className="text-2xl font-bold text-primary-dark">7. Quản lý Thông báo Email / SMS</h1>

      {msg && (
        <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs font-medium">
          {msg}
        </div>
      )}

      <div className="grid lg:grid-cols-2 gap-5">
        <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm space-y-3">
          <h2 className="font-bold text-sm text-primary-dark">Gửi thông báo hàng loạt theo bộ lọc</h2>
          <div className="text-xs text-slate-500">
            Hỗ trợ biến tự động: <code>{"{{ho_ten}}"}</code>, <code>{"{{ma_ho_so}}"}</code>, <code>{"{{ly_do}}"}</code>
          </div>
          <select
            value={tplCode}
            onChange={(e) => setTplCode(e.target.value)}
            className="w-full px-3 py-2 rounded-xl border text-xs bg-white"
          >
            {(data.templates || []).map((t: any) => (
              <option key={t.code} value={t.code}>
                {t.name} ({t.code})
              </option>
            ))}
          </select>
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="w-full px-3 py-2 rounded-xl border text-xs bg-white"
          >
            <option value="NEED_UPDATE">Hồ sơ Yêu cầu bổ sung</option>
            <option value="SUBMITTED">Hồ sơ Chờ duyệt</option>
            <option value="APPROVED">Hồ sơ Đã duyệt</option>
            <option value="ADMITTED">Hồ sơ Trúng tuyển sơ tuyển</option>
          </select>
          <input
            value={customReason}
            onChange={(e) => setCustomReason(e.target.value)}
            placeholder="Ghi chú / lý do bổ sung (tùy chọn)..."
            className="w-full px-3 py-2 rounded-xl border text-xs"
          />
          <button
            onClick={sendBatch}
            className="px-5 py-2.5 rounded-xl bg-primary text-white text-xs font-bold"
          >
            Phát thông báo hàng loạt
          </button>
        </div>

        <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm space-y-3">
          <h2 className="font-bold text-sm text-primary-dark">Mẫu thông báo hiện có</h2>
          {(data.templates || []).map((t: any) => (
            <div key={t.id} className="p-3 rounded-xl bg-surface border text-xs space-y-1">
              <div className="font-bold text-primary-dark">{t.name} ({t.code})</div>
              <div className="font-medium">{t.subject}</div>
              <div className="text-slate-600 whitespace-pre-line">{t.body}</div>
            </div>
          ))}
        </div>
      </div>

      <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm">
        <h2 className="font-bold text-sm text-primary-dark mb-3">Lịch sử gửi gần đây</h2>
        <div className="max-h-64 overflow-y-auto divide-y divide-slate-100 text-xs">
          {(data.logs || []).map((l: any) => (
            <div key={l.id} className="py-2 flex justify-between">
              <span>
                <strong>{l.recipient}</strong> — {l.subject}
              </span>
              <span className="text-emerald-700 font-semibold">{l.status}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
