"use client";

import React, { useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";

export default function AdmissionSimulationPage() {
  const [quotas, setQuotas] = useState<any[]>([]);
  const [simResult, setSimResult] = useState<any>(null);
  const [confirmStep, setConfirmStep] = useState(false);
  const [msg, setMsg] = useState("");

  useEffect(() => {
    apiFetch("/staff/admission/quotas")
      .then((res) => setQuotas(res.items || []))
      .catch(() => null);
  }, []);

  async function saveQuotas() {
    try {
      await apiFetch("/staff/admission/quotas", {
        method: "PUT",
        body: JSON.stringify({
          items: quotas.map((q) => ({ major_code: q.code, quota: Number(q.quota) })),
        }),
      });
      setMsg("Đã lưu chỉ tiêu 45 ngành.");
    } catch (e: any) {
      setMsg(e.message);
    }
  }

  async function runSimulate() {
    try {
      await saveQuotas();
      const res = await apiFetch("/staff/admission/simulate", { method: "POST" });
      setSimResult(res);
      setMsg(`Mô phỏng lọc ảo hoàn tất: ${res.total_admitted} thí sinh đủ điều kiện trúng tuyển.`);
    } catch (e: any) {
      setMsg(e.message);
    }
  }

  async function publishResults() {
    try {
      const res = await apiFetch("/staff/admission/publish", {
        method: "POST",
        body: JSON.stringify({ confirm_code: "PUBLISH" }),
      });
      setMsg(`${res.message} (${res.total_admitted} thí sinh).`);
      setConfirmStep(false);
    } catch (e: any) {
      setMsg(e.message);
    }
  }

  const simMap = new Map(
    (simResult?.majors || []).map((m: any) => [m.major_code, m])
  );

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-primary-dark">5. Xét tuyển & Điểm chuẩn dự kiến</h1>
          <p className="text-xs text-slate-500">
            Xét nguyện vọng theo thứ tự ưu tiên, điểm từ cao xuống, tie-break theo điểm Toán & thứ tự NV
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            onClick={saveQuotas}
            className="px-4 py-2 rounded-xl border border-primary text-primary text-xs font-bold bg-white"
          >
            Lưu chỉ tiêu
          </button>
          <button
            onClick={runSimulate}
            className="px-4 py-2 rounded-xl bg-primary text-white text-xs font-bold hover:bg-primary-dark"
          >
            Chạy mô phỏng lọc ảo
          </button>
          {!confirmStep ? (
            <button
              onClick={() => setConfirmStep(true)}
              className="px-4 py-2 rounded-xl bg-accent text-white text-xs font-bold hover:bg-accent-dark"
            >
              Khóa & Công bố kết quả
            </button>
          ) : (
            <button
              onClick={publishResults}
              className="px-4 py-2 rounded-xl bg-red-600 text-white text-xs font-bold"
            >
              Xác nhận lần 2: Chốt & Gửi Email
            </button>
          )}
        </div>
      </div>

      {msg && (
        <div className="p-3 rounded-xl bg-blue-50 border border-blue-200 text-primary-dark text-xs font-medium">
          {msg}
        </div>
      )}

      <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr className="bg-slate-100 text-left text-xs text-slate-600">
              <th className="py-3 px-4">Mã ngành</th>
              <th className="py-3 px-4">Tên ngành</th>
              <th className="py-3 px-4 w-28">Chỉ tiêu</th>
              <th className="py-3 px-4 text-right">Chuẩn tham khảo</th>
              <th className="py-3 px-4 text-right">Số trúng tuyển (dự kiến)</th>
              <th className="py-3 px-4 text-right">Điểm chuẩn dự kiến</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {quotas.map((q, idx) => {
              const sim: any = simMap.get(q.code);
              return (
                <tr key={q.code} className="hover:bg-slate-50">
                  <td className="py-2.5 px-4 font-mono font-bold text-primary-dark">{q.code}</td>
                  <td className="py-2.5 px-4 font-medium">{q.name}</td>
                  <td className="py-2 px-4">
                    <input
                      type="number"
                      value={q.quota}
                      onChange={(e) => {
                        const v = Number(e.target.value);
                        setQuotas((prev) =>
                          prev.map((item, i) => (i === idx ? { ...item, quota: v } : item))
                        );
                      }}
                      className="w-20 px-2 py-1 rounded border border-slate-300 text-xs"
                    />
                  </td>
                  <td className="py-2.5 px-4 text-right text-slate-500">
                    {q.benchmark_ref?.toFixed(2)}
                  </td>
                  <td className="py-2.5 px-4 text-right font-semibold text-emerald-700">
                    {sim ? sim.admitted_count : "—"}
                  </td>
                  <td className="py-2.5 px-4 text-right font-bold text-accent-dark">
                    {sim
                      ? sim.projected_benchmark?.toFixed(2)
                      : q.projected_benchmark != null
                      ? q.projected_benchmark.toFixed(2)
                      : "—"}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
