"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { apiFetch } from "@/lib/api";
import { Eye, Search } from "lucide-react";

const STATUS_LABELS: Record<string, string> = {
  DRAFT: "Mới tải ảnh (Nháp)",
  SUBMITTED: "Chờ duyệt",
  REVIEWING: "Đang duyệt",
  APPROVED: "Đã duyệt",
  NEED_UPDATE: "Yêu cầu bổ sung",
  ADMITTED: "Trúng tuyển sơ tuyển",
  REJECTED: "Từ chối",
};

export default function AllProfilesPage() {
  const [q, setQ] = useState("");
  const [status, setStatus] = useState("");
  const [alertCode, setAlertCode] = useState("");
  const [page, setPage] = useState(1);
  const [data, setData] = useState<any>({ items: [], total: 0 });
  const [selected, setSelected] = useState<any>(null);

  useEffect(() => {
    const params = new URLSearchParams({
      page: String(page),
      page_size: "15",
      q,
      status,
      alert_code: alertCode,
    });
    apiFetch(`/staff/profiles?${params.toString()}`)
      .then(setData)
      .catch(() => null);
  }, [page, q, status, alertCode]);

  async function viewDetail(id: number) {
    const d = await apiFetch(`/staff/profiles/${id}`);
    setSelected(d);
  }

  return (
    <div className="space-y-5">
      <h1 className="text-2xl font-bold text-primary-dark">3. Tất cả hồ sơ thí sinh</h1>

      {/* Bộ lọc */}
      <div className="bg-white p-4 rounded-2xl border border-slate-200 shadow-sm grid md:grid-cols-4 gap-3">
        <div className="md:col-span-2 relative">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-3" />
          <input
            value={q}
            onChange={(e) => {
              setPage(1);
              setQ(e.target.value);
            }}
            placeholder="Tìm theo Mã hồ sơ, Họ tên không dấu, CCCD, SĐT..."
            className="w-full pl-9 pr-3 py-2 rounded-xl border border-slate-300 text-sm"
          />
        </div>
        <select
          value={status}
          onChange={(e) => {
            setPage(1);
            setStatus(e.target.value);
          }}
          className="px-3 py-2 rounded-xl border border-slate-300 text-sm bg-white"
        >
          <option value="">-- Mọi trạng thái --</option>
          <option value="DRAFT">Mới tải ảnh (Bản nháp)</option>
          <option value="SUBMITTED">Đã nộp (Chờ duyệt)</option>
          <option value="REVIEWING">Đang duyệt</option>
          <option value="APPROVED">Đã duyệt</option>
          <option value="NEED_UPDATE">Yêu cầu bổ sung</option>
          <option value="ADMITTED">Trúng tuyển sơ tuyển</option>
          <option value="REJECTED">Từ chối</option>
        </select>
        <select
          value={alertCode}
          onChange={(e) => {
            setPage(1);
            setAlertCode(e.target.value);
          }}
          className="px-3 py-2 rounded-xl border border-slate-300 text-sm bg-white"
        >
          <option value="">-- Mọi loại cảnh báo --</option>
          <option value="NAME_MISMATCH">NAME_MISMATCH (Lệch tên)</option>
          <option value="GRADE_MISMATCH">GRADE_MISMATCH (Sai lớp)</option>
          <option value="DUPLICATE_IMAGE">DUPLICATE_IMAGE (Trùng ảnh)</option>
          <option value="SCORE_EDITED">SCORE_EDITED (Sửa điểm)</option>
          <option value="FORMULA_ANOMALY">FORMULA_ANOMALY (Lệch CT)</option>
          <option value="LOW_CONFIDENCE">LOW_CONFIDENCE (Ảnh mờ)</option>
        </select>
      </div>

      {/* Bảng hồ sơ phân trang */}
      <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr className="bg-slate-100 text-left text-xs text-slate-600">
              <th className="py-3 px-4">Mã hồ sơ</th>
              <th className="py-3 px-4">Họ tên</th>
              <th className="py-3 px-4">CCCD</th>
              <th className="py-3 px-4">SĐT</th>
              <th className="py-3 px-4">NV1</th>
              <th className="py-3 px-4">Trạng thái & Ảnh</th>
              <th className="py-3 px-4 text-right">Thao tác</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {(data.items || []).map((p: any) => (
              <tr key={p.id} className="hover:bg-slate-50">
                <td className="py-3 px-4 font-mono font-bold text-primary-dark">
                  {p.profile_code || `#${p.id}`}
                </td>
                <td className="py-3 px-4 font-medium">{p.full_name}</td>
                <td className="py-3 px-4 font-mono text-xs">{p.cccd || "—"}</td>
                <td className="py-3 px-4 text-xs">{p.phone || "—"}</td>
                <td className="py-3 px-4 text-xs">
                  {p.nv1_major ? `${p.nv1_major} (${p.nv1_score?.toFixed(2)})` : "Chưa chọn"}
                </td>
                <td className="py-3 px-4 text-xs font-semibold">
                  {STATUS_LABELS[p.status] || p.status}{" "}
                  <span className="font-normal text-slate-500">({p.doc_count ?? 0} ảnh)</span>
                </td>
                <td className="py-3 px-4 text-right space-x-1.5 whitespace-nowrap">
                  <Link
                    href={`/can-bo/hang-doi?profile_id=${p.id}`}
                    className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-accent/15 text-accent-dark text-xs font-semibold hover:bg-accent/25"
                  >
                    <Eye className="w-3.5 h-3.5" /> Ảnh & OCR
                  </Link>
                  <button
                    onClick={() => viewDetail(p.id)}
                    className="px-2.5 py-1 rounded-lg bg-primary-light text-primary text-xs font-semibold hover:bg-blue-100"
                  >
                    Lịch sử
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>

        <div className="p-3 border-t border-slate-100 flex items-center justify-between text-xs text-slate-500">
          <span>Tổng số: {data.total} hồ sơ</span>
          <div className="flex gap-2">
            <button
              disabled={page <= 1}
              onClick={() => setPage((p) => p - 1)}
              className="px-3 py-1 rounded border disabled:opacity-40"
            >
              Trang trước
            </button>
            <button
              disabled={page * 15 >= data.total}
              onClick={() => setPage((p) => p + 1)}
              className="px-3 py-1 rounded border disabled:opacity-40"
            >
              Trang sau
            </button>
          </div>
        </div>
      </div>

      {/* Modal Chi tiết & Lịch sử */}
      {selected && (
        <div className="fixed inset-0 bg-black/40 z-50 flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-3xl w-full max-h-[85vh] overflow-y-auto p-6 space-y-4 shadow-2xl">
            <div className="flex justify-between items-center">
              <h2 className="font-bold text-lg text-primary-dark">
                Hồ sơ {selected.profile_code || `#${selected.id}`} — {selected.full_name}
              </h2>
              <div className="flex items-center gap-2">
                {selected.can_view_images && (
                  <Link
                    href={`/can-bo/hang-doi?profile_id=${selected.id}`}
                    className="text-xs px-3 py-1.5 rounded-lg bg-accent text-white font-semibold hover:bg-accent-dark"
                  >
                    Mở đối soát ảnh học bạ & OCR →
                  </Link>
                )}
                <button
                  onClick={() => setSelected(null)}
                  className="text-xs px-3 py-1.5 rounded-lg border"
                >
                  Đóng
                </button>
              </div>
            </div>
            <div className="grid grid-cols-2 gap-3 text-xs bg-surface p-3.5 rounded-xl">
              <div>CCCD: <strong>{selected.cccd}</strong></div>
              <div>SĐT: <strong>{selected.phone}</strong></div>
              <div>Email: <strong>{selected.email}</strong></div>
              <div>Trạng thái: <strong>{selected.status}</strong></div>
              <div>Trường THPT: <strong>{selected.high_school_12}</strong></div>
              <div>Ưu tiên: <strong>{selected.priority_area} / {selected.priority_group}</strong></div>
            </div>
            {!selected.can_view_images && (
              <div className="text-xs text-amber-700 bg-amber-50 p-2.5 rounded-lg">
                Vai trò Hỗ trợ (SUPPORT): Đã ẩn ảnh học bạ và che số CCCD theo phân quyền bảo mật.
              </div>
            )}
            <div>
              <h3 className="font-bold text-xs text-slate-700 mb-2">Nguyện vọng:</h3>
              {selected.wishes?.map((w: any) => (
                <div key={w.priority_order} className="text-xs py-1 border-b border-slate-100">
                  NV{w.priority_order}: [{w.major_code}] {w.major_name} — Tổ hợp {w.combo_code} — Tổng: <strong>{w.total_score.toFixed(2)}</strong>
                </div>
              ))}
            </div>
            <div>
              <h3 className="font-bold text-xs text-slate-700 mb-2">Lịch sử thao tác duyệt:</h3>
              {(selected.history || []).length === 0 ? (
                <div className="text-xs text-slate-400">Chưa có lịch sử duyệt.</div>
              ) : (
                selected.history.map((h: any) => (
                  <div key={h.id} className="text-xs py-1.5 border-b border-slate-100 flex justify-between">
                    <span>
                      <strong>{h.actor_name}</strong>: {h.action} {h.reason ? `(${h.reason})` : ""}
                    </span>
                    <span className="text-slate-400">{new Date(h.created_at).toLocaleString("vi-VN")}</span>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
