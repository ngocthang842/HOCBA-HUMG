"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { apiFetch, getAccessToken, getApiBase } from "@/lib/api";
import { AlertTriangle, CheckCircle2, Download, Edit3, Award } from "lucide-react";

const TRACKER_STEPS = [
  { key: "SUBMITTED", label: "1. Đã nộp hồ sơ" },
  { key: "REVIEWING", label: "2. Đang xét duyệt" },
  { key: "RESULT", label: "3. Kết quả sơ tuyển" },
  { key: "CONFIRMED", label: "4. Xác nhận nhập học" },
];

function getStepIndex(status: string): number {
  if (status === "DRAFT") return -1;
  if (status === "SUBMITTED") return 0;
  if (status === "REVIEWING" || status === "NEED_UPDATE" || status === "PROPOSE_REJECT") return 1;
  if (status === "APPROVED" || status === "ADMITTED" || status === "REJECTED") return 2;
  if (status === "CONFIRMED") return 3;
  return 0;
}

export default function MyProfilePage() {
  const router = useRouter();
  const [profile, setProfile] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [msg, setMsg] = useState("");

  useEffect(() => {
    if (!getAccessToken()) {
      router.push("/dang-nhap");
      return;
    }
    apiFetch("/candidate/profile")
      .then(setProfile)
      .catch(() => null)
      .finally(() => setLoading(false));
  }, [router]);

  async function downloadPdf(endpoint: string, filename: string) {
    const res = await fetch(`${getApiBase()}${endpoint}`, {
      headers: { Authorization: `Bearer ${getAccessToken()}` },
    });
    if (!res.ok) return;
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    a.click();
    URL.revokeObjectURL(url);
  }

  async function handleConfirmAdmission() {
    try {
      const updated = await apiFetch("/candidate/confirm-admission", { method: "POST" });
      setProfile(updated);
      setMsg("Chúc mừng! Bạn đã xác nhận nhập học sơ tuyển thành công.");
    } catch (e: any) {
      setMsg(e.message);
    }
  }

  if (loading) {
    return <div className="max-w-5xl mx-auto p-10 text-center">Đang tải thông tin hồ sơ...</div>;
  }

  if (!profile) {
    return <div className="max-w-5xl mx-auto p-10 text-center">Chưa có dữ liệu hồ sơ.</div>;
  }

  const currentIdx = getStepIndex(profile.status);
  const canEdit = ["DRAFT", "SUBMITTED", "NEED_UPDATE"].includes(profile.status);

  return (
    <div className="max-w-5xl mx-auto px-4 py-8 space-y-6">
      <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="text-xs text-slate-500">Hồ sơ xét tuyển học bạ năm 2026</div>
            <h1 className="text-xl md:text-2xl font-bold text-primary-dark">
              {profile.full_name || "Thí sinh"} —{" "}
              <span className="text-accent-dark">{profile.profile_code || "Bản nháp"}</span>
            </h1>
          </div>

          <div className="flex flex-wrap gap-2">
            {canEdit && (
              <Link
                href="/thi-sinh/dang-ky"
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-primary text-white text-sm font-semibold hover:bg-primary-dark"
              >
                <Edit3 className="w-4 h-4" />
                Cập nhật hồ sơ
              </Link>
            )}
            <button
              onClick={() =>
                downloadPdf(
                  "/candidate/profile/pdf",
                  `Phieu_DKXT_${profile.profile_code || "MDA"}.pdf`
                )
              }
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl border border-primary text-primary text-sm font-semibold hover:bg-primary-light"
            >
              <Download className="w-4 h-4" />
              Tải phiếu đăng ký (PDF)
            </button>
          </div>
        </div>

        {/* Stepper 4 bước */}
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3 pt-2">
          {TRACKER_STEPS.map((st, idx) => {
            const done = currentIdx >= idx;
            return (
              <div
                key={st.key}
                className={`p-3.5 rounded-xl border text-xs font-semibold flex items-center gap-2 ${
                  done
                    ? "bg-primary-light border-primary text-primary-dark"
                    : "bg-slate-50 border-slate-200 text-slate-400"
                }`}
              >
                <CheckCircle2 className={`w-4 h-4 ${done ? "text-primary" : "text-slate-300"}`} />
                <span>{st.label}</span>
              </div>
            );
          })}
        </div>

        {msg && (
          <div className="p-3.5 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-800 text-sm">
            {msg}
          </div>
        )}

        {/* Ghi chú của cán bộ nếu Yêu cầu bổ sung */}
        {profile.reviewer_note && (
          <div className="p-4 rounded-xl bg-amber-50 border border-amber-300 text-amber-900 text-sm space-y-1">
            <div className="font-bold">Ghi chú từ Cán bộ xét duyệt:</div>
            <p>{profile.reviewer_note}</p>
          </div>
        )}

        {/* Kết quả trúng tuyển sớm */}
        {(profile.status === "ADMITTED" || profile.status === "CONFIRMED") && (
          <div className="p-5 rounded-2xl bg-emerald-50 border-2 border-emerald-400 space-y-3">
            <div className="flex items-center gap-2 text-emerald-800 font-bold text-base">
              <Award className="w-5 h-5" />
              <span>Chúc mừng! Bạn đủ điều kiện trúng tuyển sớm phương thức Học bạ</span>
            </div>
            <p className="text-sm text-emerald-900">
              Ngành trúng tuyển: <strong>{profile.admitted_major_name}</strong> ({profile.admitted_major_code}) • Tổ hợp:{" "}
              <strong>{profile.admitted_combo_code}</strong> • Điểm xét tuyển:{" "}
              <strong>{profile.admitted_score?.toFixed(2)}</strong>
            </p>
            <div className="flex flex-wrap gap-3">
              {profile.status === "ADMITTED" && (
                <button
                  onClick={handleConfirmAdmission}
                  className="bg-emerald-600 hover:bg-emerald-700 text-white font-semibold px-5 py-2.5 rounded-xl text-sm"
                >
                  Xác nhận nhập học
                </button>
              )}
              <button
                onClick={() =>
                  downloadPdf(
                    "/candidate/profile/admission-letter",
                    `Giay_Bao_${profile.profile_code}.pdf`
                  )
                }
                className="bg-white border border-emerald-600 text-emerald-800 font-semibold px-4 py-2.5 rounded-xl text-sm"
              >
                Tải giấy báo sơ tuyển (PDF)
              </button>
            </div>
          </div>
        )}

        {/* Nguyện vọng đã đăng ký */}
        <div>
          <h2 className="font-bold text-sm text-slate-800 mb-2.5">Nguyện vọng đã đăng ký:</h2>
          <div className="space-y-2">
            {(profile.wishes || []).map((w: any) => (
              <div
                key={w.id}
                className="p-3.5 rounded-xl border border-slate-200 flex flex-wrap justify-between items-center gap-2 text-sm"
              >
                <div>
                  <span className="font-bold text-primary mr-2">NV{w.priority_order}:</span>
                  <span className="font-semibold">
                    [{w.major_code}] {w.major_name}
                  </span>
                  <span className="text-xs text-slate-500 ml-2">(Tổ hợp {w.combo_code})</span>
                </div>
                <div className="font-bold text-primary-dark">
                  {w.total_score?.toFixed(2)} điểm ({w.probability_label})
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Khung nhắc bắt buộc đăng ký nguyện vọng trên Cổng Bộ GD&ĐT */}
      <div className="bg-amber-50 border-2 border-accent rounded-2xl p-5 flex gap-3.5">
        <AlertTriangle className="w-6 h-6 text-accent-dark shrink-0 mt-0.5" />
        <div className="text-sm text-slate-800 space-y-1">
          <div className="font-bold text-accent-dark text-base">
            Nhắc nhở quan trọng: Đăng ký nguyện vọng trên Cổng Bộ GD&ĐT
          </div>
          <p>
            Để kết quả xét tuyển học bạ có giá trị trúng tuyển chính thức, bạn nhớ truy cập Cổng thông tin tuyển sinh của Bộ GD&ĐT, đăng ký nguyện vọng với mã trường{" "}
            <strong className="text-primary-dark">MDA</strong> (Trường Đại học Mỏ - Địa chất) theo đúng lịch của Bộ GD&ĐT.
          </p>
        </div>
      </div>
    </div>
  );
}
