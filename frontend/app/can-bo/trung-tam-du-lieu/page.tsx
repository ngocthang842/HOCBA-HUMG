"use client";

import React, { useEffect, useState } from "react";
import { apiFetch, resolveBackendUrl } from "@/lib/api";

const TABS = [
  { key: "catalog", label: "1. Danh mục" },
  { key: "rounds", label: "2. Đợt tuyển sinh" },
  { key: "exports", label: "3. Dữ liệu thí sinh" },
  { key: "quality", label: "4. Chất lượng dữ liệu" },
  { key: "storage", label: "5. Kho ảnh" },
  { key: "ocr", label: "6. Dữ liệu đọc học bạ" },
  { key: "backups", label: "7. Sao lưu & lưu trữ" },
];

export default function DataCenterPage() {
  const [tab, setTab] = useState("catalog");
  const [catalog, setCatalog] = useState<any>({ majors: [], faculties: [] });
  const [rounds, setRounds] = useState<any[]>([]);
  const [quality, setQuality] = useState<any>({ issues: [] });
  const [storageStats, setStorageStats] = useState<any>(null);
  const [ocrItems, setOcrItems] = useState<any[]>([]);
  const [backups, setBackups] = useState<any[]>([]);
  const [msg, setMsg] = useState("");

  useEffect(() => {
    if (tab === "catalog") apiFetch("/staff/datacenter/catalog").then(setCatalog).catch(() => null);
    if (tab === "rounds") apiFetch("/staff/datacenter/rounds").then((r) => setRounds(r.items || [])).catch(() => null);
    if (tab === "quality") apiFetch("/staff/datacenter/quality").then(setQuality).catch(() => null);
    if (tab === "storage") apiFetch("/staff/datacenter/storage-stats").then(setStorageStats).catch(() => null);
    if (tab === "ocr") apiFetch("/staff/datacenter/ocr-corrections").then((r) => setOcrItems(r.items || [])).catch(() => null);
    if (tab === "backups") apiFetch("/staff/datacenter/backups").then((r) => setBackups(r.items || [])).catch(() => null);
  }, [tab]);

  async function triggerDownload(path: string, method = "POST") {
    try {
      const res = await apiFetch(path, { method });
      if (res.download_url) {
        window.open(resolveBackendUrl(res.download_url), "_blank");
      }
      setMsg("Đã tạo tệp xuất dữ liệu thành công.");
    } catch (e: any) {
      setMsg(e.message);
    }
  }

  async function importExcel(file: File) {
    const fd = new FormData();
    fd.append("file", file);
    try {
      const res = await apiFetch("/staff/datacenter/catalog/import-excel", {
        method: "POST",
        body: fd,
      });
      if (res.errors?.length) {
        setMsg(`Lỗi dòng Excel: ${JSON.stringify(res.errors[0])}`);
      } else {
        setMsg(`Đã nhập thành công ${res.imported} ngành từ tệp Excel.`);
        apiFetch("/staff/datacenter/catalog").then(setCatalog);
      }
    } catch (e: any) {
      setMsg(e.message);
    }
  }

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold text-primary-dark">6. Trung tâm dữ liệu (7 phân hệ)</h1>
        <p className="text-xs text-slate-500">Quản trị danh mục, xuất dữ liệu chuẩn Bộ GD&ĐT, vòng lặp cải thiện dữ liệu đọc học bạ & sao lưu</p>
      </div>

      <div className="flex flex-wrap gap-1.5 bg-white p-2 rounded-2xl border border-slate-200">
        {TABS.map((t) => (
          <button
            key={t.key}
            onClick={() => setTab(t.key)}
            className={`px-3.5 py-2 rounded-xl text-xs font-semibold transition ${
              tab === t.key ? "bg-primary text-white" : "text-slate-600 hover:bg-slate-100"
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {msg && (
        <div className="p-3 rounded-xl bg-blue-50 border border-blue-200 text-primary-dark text-xs font-medium">
          {msg}
        </div>
      )}

      {tab === "catalog" && (
        <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm space-y-4">
          <div className="flex flex-wrap justify-between items-center gap-2">
            <h2 className="font-bold text-sm text-primary-dark">
              Danh mục {catalog.majors?.length || 0} ngành & {catalog.faculties?.length || 0} khoa
            </h2>
            <div className="flex gap-2">
              <button
                onClick={() => triggerDownload("/staff/datacenter/catalog/export-excel", "GET")}
                className="px-3 py-1.5 rounded-lg bg-primary text-white text-xs font-semibold"
              >
                Xuất Excel (File mẫu)
              </button>
              <label className="px-3 py-1.5 rounded-lg border border-primary text-primary text-xs font-semibold cursor-pointer">
                Nhập Excel
                <input
                  type="file"
                  accept=".xlsx"
                  className="hidden"
                  onChange={(e) => {
                    const f = e.target.files?.[0];
                    if (f) importExcel(f);
                  }}
                />
              </label>
            </div>
          </div>

          <div className="max-h-96 overflow-y-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="bg-slate-100 text-left">
                  <th className="py-2 px-3">Mã</th>
                  <th className="py-2 px-3">Tên ngành</th>
                  <th className="py-2 px-3">Tổ hợp</th>
                  <th className="py-2 px-3 text-right">Chỉ tiêu</th>
                  <th className="py-2 px-3 text-right">Điểm chuẩn TK</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {(catalog.majors || []).map((m: any) => (
                  <tr key={m.id}>
                    <td className="py-2 px-3 font-mono font-bold">{m.code}</td>
                    <td className="py-2 px-3">{m.name}</td>
                    <td className="py-2 px-3">{(m.accepted_combinations || []).join(", ")}</td>
                    <td className="py-2 px-3 text-right">{m.quota}</td>
                    <td className="py-2 px-3 text-right font-semibold">{m.benchmark_ref}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === "rounds" && (
        <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm space-y-3">
          <h2 className="font-bold text-sm text-primary-dark">Các đợt tuyển sinh</h2>
          {rounds.map((r) => (
            <div key={r.id} className="p-4 rounded-xl border border-slate-200 flex flex-wrap justify-between items-center gap-2 text-xs">
              <div>
                <div className="font-bold text-sm text-slate-900">{r.name} ({r.code})</div>
                <div className="text-slate-500">
                  {new Date(r.start_at).toLocaleDateString("vi-VN")} – {new Date(r.end_at).toLocaleDateString("vi-VN")} • Trạng thái: <strong>{r.status}</strong>
                </div>
              </div>
              <button
                onClick={async () => {
                  await apiFetch(`/staff/datacenter/rounds/${r.id}`, {
                    method: "PATCH",
                    body: JSON.stringify({ is_locked: !r.is_locked }),
                  });
                  const res = await apiFetch("/staff/datacenter/rounds");
                  setRounds(res.items || []);
                }}
                className="px-3 py-1.5 rounded-lg border text-xs font-semibold"
              >
                {r.is_locked ? "Mở khóa chỉnh sửa" : "Khóa chỉnh sửa"}
              </button>
            </div>
          ))}
        </div>
      )}

      {tab === "exports" && (
        <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm space-y-4">
          <h2 className="font-bold text-sm text-primary-dark">Xuất dữ liệu tổng hợp thí sinh & Ảnh học bạ</h2>
          <div className="flex flex-wrap gap-3">
            <button
              onClick={() => triggerDownload("/staff/datacenter/exports/candidates?format=excel")}
              className="px-4 py-2.5 rounded-xl bg-primary text-white text-xs font-bold"
            >
              Xuất Excel toàn bộ thí sinh (.xlsx)
            </button>
            <button
              onClick={() => triggerDownload("/staff/datacenter/exports/candidates?format=csv")}
              className="px-4 py-2.5 rounded-xl bg-emerald-600 text-white text-xs font-bold"
            >
              Xuất CSV định dạng chuẩn Bộ GD&ĐT (.csv)
            </button>
            <button
              onClick={() => triggerDownload("/staff/datacenter/exports/images-zip")}
              className="px-4 py-2.5 rounded-xl bg-accent text-white text-xs font-bold"
            >
              Xuất gói ZIP ảnh học bạ (.zip)
            </button>
          </div>
        </div>
      )}

      {tab === "quality" && (
        <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm space-y-3">
          <h2 className="font-bold text-sm text-primary-dark">
            Kiểm tra chất lượng dữ liệu ({quality.total_issues || 0} cảnh báo)
          </h2>
          {(quality.issues || []).length === 0 ? (
            <div className="text-xs text-emerald-700">Dữ liệu sạch: Không phát hiện trùng CCCD, trùng pHash hay điểm ngoài thang 0–10.</div>
          ) : (
            quality.issues.map((iss: any, idx: number) => (
              <div key={idx} className="p-3 rounded-xl bg-amber-50 border border-amber-200 text-xs">
                <strong>[{iss.type}]</strong> {iss.detail}
              </div>
            ))
          )}
        </div>
      )}

      {tab === "storage" && storageStats && (
        <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm space-y-4">
          <h2 className="font-bold text-sm text-primary-dark">Thống kê Kho ảnh học bạ</h2>
          <div className="grid grid-cols-3 gap-4 text-xs">
            <div className="p-3 rounded-xl bg-surface">Tổng số tệp: <strong>{storageStats.total_objects}</strong></div>
            <div className="p-3 rounded-xl bg-surface">Dung lượng: <strong>{(storageStats.total_bytes / 1024).toFixed(1)} KB</strong></div>
            <div className="p-3 rounded-xl bg-surface">Ảnh mồ côi: <strong>{storageStats.orphan_count}</strong></div>
          </div>
          <button
            onClick={async () => {
              const res = await apiFetch("/staff/datacenter/storage-cleanup", { method: "POST" });
              setMsg(`Đã dọn dẹp ${res.deleted_orphans} ảnh mồ côi.`);
              apiFetch("/staff/datacenter/storage-stats").then(setStorageStats);
            }}
            className="px-4 py-2 rounded-xl bg-red-600 text-white text-xs font-bold"
          >
            Dọn dẹp ảnh mồ côi
          </button>
        </div>
      )}

      {tab === "ocr" && (
        <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm space-y-4">
          <div className="flex justify-between items-center">
            <h2 className="font-bold text-sm text-primary-dark">
              Các ô điểm đã sửa so với máy đọc ({ocrItems.length} mẫu phục vụ train lại model)
            </h2>
            <button
              onClick={() => triggerDownload("/staff/datacenter/ocr-corrections/export")}
              className="px-3.5 py-2 rounded-xl bg-primary text-white text-xs font-bold"
            >
              Xuất tập dữ liệu huấn luyện lại (.csv)
            </button>
          </div>
          <table className="w-full text-xs">
            <thead>
              <tr className="bg-slate-100 text-left">
                <th className="py-2 px-3">Hồ sơ</th>
                <th className="py-2 px-3">Lớp</th>
                <th className="py-2 px-3">Môn</th>
                <th className="py-2 px-3">Máy đọc</th>
                <th className="py-2 px-3">Giá trị xác nhận</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {ocrItems.map((it) => (
                <tr key={it.score_id}>
                  <td className="py-2 px-3">#{it.profile_id}</td>
                  <td className="py-2 px-3">Lớp {it.grade_level}</td>
                  <td className="py-2 px-3 font-semibold">{it.subject_code}</td>
                  <td className="py-2 px-3 text-slate-500">{it.ocr_cn ?? "—"}</td>
                  <td className="py-2 px-3 font-bold text-primary">{it.confirmed_cn ?? "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {tab === "backups" && (
        <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm space-y-4">
          <div className="flex justify-between items-center">
            <h2 className="font-bold text-sm text-primary-dark">Sao lưu & Lưu trữ hệ thống</h2>
            <button
              onClick={async () => {
                await triggerDownload("/staff/datacenter/backups/create");
                const r = await apiFetch("/staff/datacenter/backups");
                setBackups(r.items || []);
              }}
              className="px-4 py-2 rounded-xl bg-primary text-white text-xs font-bold"
            >
              Tạo bản sao lưu thủ công ngay
            </button>
          </div>
          <div className="space-y-2 text-xs">
            {backups.map((b) => (
              <div key={b.key} className="p-3 rounded-xl border flex justify-between">
                <span className="font-mono">{b.key}</span>
                <span>{b.size} bytes</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
