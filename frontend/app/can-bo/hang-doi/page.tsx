"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import { apiFetch, resolveBackendUrl } from "@/lib/api";
import { BboxMiniCrop } from "@/components/BboxMiniCrop";
import { AlertTriangle, Check, Eye, Play, RefreshCw, XCircle } from "lucide-react";

const UPDATE_TEMPLATES = [
  "Ảnh chụp học bạ bị mờ/lóa, vui lòng chụp lại rõ nét cả họ tên và điểm.",
  "Ảnh học bạ tải lên nhầm khối lớp, vui lòng tải đúng ảnh từng lớp 10, 11, 12.",
  "Họ tên trên học bạ chưa khớp với thông tin khai báo, vui lòng kiểm tra hoặc bổ sung giấy khai sinh.",
  "Một số ô điểm sửa tay chưa khớp với ảnh học bạ gốc.",
];

const STATUS_BADGE_MAP: Record<string, { label: string; cls: string }> = {
  DRAFT: { label: "Mới tải ảnh (Nháp)", cls: "bg-sky-100 text-sky-800" },
  SUBMITTED: { label: "Đã nộp (Chờ duyệt)", cls: "bg-blue-100 text-blue-800" },
  REVIEWING: { label: "Đang đối soát", cls: "bg-indigo-100 text-indigo-800" },
  APPROVED: { label: "Đã duyệt", cls: "bg-emerald-100 text-emerald-800" },
  NEED_UPDATE: { label: "Yêu cầu bổ sung", cls: "bg-amber-100 text-amber-800" },
  PROPOSE_REJECT: { label: "Đề xuất từ chối", cls: "bg-rose-100 text-rose-800" },
  REJECTED: { label: "Từ chối", cls: "bg-red-100 text-red-800" },
  ADMITTED: { label: "Trúng tuyển sơ tuyển", cls: "bg-teal-100 text-teal-800" },
  CONFIRMED: { label: "Đã xác nhận nhập học", cls: "bg-emerald-200 text-emerald-900" },
};

export default function ReviewQueuePage() {
  const [queue, setQueue] = useState<any[]>([]);
  const [scope, setScope] = useState<"queue" | "all">("queue");
  const [loadingQueue, setLoadingQueue] = useState<boolean>(true);
  const [loadingDetail, setLoadingDetail] = useState<boolean>(false);
  const [detail, setDetail] = useState<any>(null);
  const [activeGrade, setActiveGrade] = useState<number>(12);
  const [showBoxes, setShowBoxes] = useState<boolean>(true);
  const [activeScoreId, setActiveScoreId] = useState<number | null>(null);
  const [activeHighlight, setActiveHighlight] = useState<number[] | null>(null);
  const [activeSubjectBox, setActiveSubjectBox] = useState<number[] | null>(null);
  const staffImageRef = useRef<HTMLDivElement | null>(null);
  const [reason, setReason] = useState<string>("");
  const [msg, setMsg] = useState<string>("");

  useEffect(() => {
    setActiveScoreId(null);
    setActiveHighlight(null);
    setActiveSubjectBox(null);
  }, [activeGrade, detail?.id]);

  const loadQueue = useCallback(
    (targetScope: "queue" | "all" = scope) => {
      setLoadingQueue(true);
      apiFetch(`/staff/queue?scope=${targetScope}`)
        .then((res) => setQueue(res.items || []))
        .catch(() => null)
        .finally(() => setLoadingQueue(false));
    },
    [scope]
  );

  useEffect(() => {
    loadQueue(scope);
  }, [loadQueue, scope]);

  const openProfile = useCallback(async (id: number) => {
    setLoadingDetail(true);
    try {
      const d = await apiFetch(`/staff/profiles/${id}`);
      setDetail(d);
      setReason(d.reviewer_note || "");
      const docsWithImg = (d.documents || []).filter((doc: any) => Boolean(doc.image_url));
      if (docsWithImg.length > 0 && !docsWithImg.some((doc: any) => doc.grade_level === 12)) {
        setActiveGrade(docsWithImg[0].grade_level);
      } else {
        setActiveGrade(12);
      }
    } finally {
      setLoadingDetail(false);
    }
  }, []);

  useEffect(() => {
    if (typeof window === "undefined") return;
    const pidParam = new URLSearchParams(window.location.search).get("profile_id");
    if (pidParam && /^\d+$/.test(pidParam)) {
      openProfile(Number(pidParam)).catch(() => null);
    }
  }, [openProfile]);

  async function claimNext() {
    setMsg("");
    try {
      const res = await apiFetch("/staff/queue/claim-next", { method: "POST" });
      if (!res.claimed) {
        setMsg(res.message);
        return;
      }
      loadQueue();
      await openProfile(res.profile_id);
    } catch (e: any) {
      setMsg(e.message);
    }
  }

  async function submitAction(action: "APPROVE" | "NEED_UPDATE" | "PROPOSE_REJECT" | "REJECT") {
    if (!detail) return;
    try {
      await apiFetch(`/staff/profiles/${detail.id}/action`, {
        method: "POST",
        body: JSON.stringify({ action, reason }),
      });
      setMsg(`Đã thực hiện ${action} cho hồ sơ ${detail.profile_code}`);
      setDetail(null);
      setReason("");
      loadQueue();
    } catch (e: any) {
      setMsg(e.message);
    }
  }

  // Keyboard shortcuts: A (Approve), R (Need Update), N (Claim Next)
  useEffect(() => {
    function onKeyDown(e: KeyboardEvent) {
      const tag = (e.target as HTMLElement)?.tagName;
      if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;
      if (e.key.toLowerCase() === "n") {
        e.preventDefault();
        claimNext();
      } else if (e.key.toLowerCase() === "a" && detail) {
        e.preventDefault();
        submitAction("APPROVE");
      } else if (e.key.toLowerCase() === "r" && detail) {
        e.preventDefault();
        submitAction("NEED_UPDATE");
      }
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  });

  // Heartbeat lock renewal every 3 minutes while reviewing
  useEffect(() => {
    if (!detail) return;
    const t = setInterval(() => {
      apiFetch(`/staff/profiles/${detail.id}/heartbeat`, { method: "POST" }).catch(() => null);
    }, 180000);
    return () => clearInterval(t);
  }, [detail]);

  const activeDoc = detail?.documents?.find((d: any) => d.grade_level === activeGrade);
  const gradeScores = (detail?.scores || []).filter((s: any) => s.grade_level === activeGrade);

  function focusScoreOnReview(s: any) {
    setActiveScoreId(s?.id ?? null);
    const cellBbox: number[] | null = Array.isArray(s?.cell_bbox) && s.cell_bbox.length === 4 ? s.cell_bbox : null;
    setActiveHighlight(cellBbox);
    if (!cellBbox) {
      setActiveSubjectBox(null);
      return;
    }
    const cellCy = cellBbox[1] + cellBbox[3] * 0.5;
    const monBoxes = (activeDoc?.boxes || []).filter(
      (b: any) => b.cls === "ten_mon" && Array.isArray(b.bbox) && b.bbox.length === 4
    );
    let bestMon: number[] | null = null;
    let bestDist = 0.06;
    for (const mb of monBoxes) {
      const mCy = mb.bbox[1] + mb.bbox[3] * 0.5;
      const dist = Math.abs(mCy - cellCy);
      if (dist < bestDist) {
        bestDist = dist;
        bestMon = mb.bbox;
      }
    }
    setActiveSubjectBox(bestMon);
    if (staffImageRef.current) {
      const el = staffImageRef.current;
      const targetTop = Math.max(0, cellBbox[1] * el.scrollHeight - el.clientHeight / 2);
      el.scrollTo({ top: targetTop, behavior: "smooth" });
    }
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-primary-dark">2. Hàng đợi xét duyệt song song</h1>
          <p className="text-xs text-slate-500">
            Khóa hồ sơ 15 phút (SKIP LOCKED) • Phím tắt: <strong>N</strong> (Nhận tiếp) · <strong>A</strong> (Duyệt) · <strong>R</strong> (Yêu cầu bổ sung)
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <div className="inline-flex rounded-xl border border-slate-200 bg-white p-0.5 text-xs">
            <button
              onClick={() => {
                setDetail(null);
                setScope("queue");
              }}
              className={`px-3 py-1.5 rounded-lg font-semibold transition ${
                scope === "queue" ? "bg-primary text-white" : "text-slate-600 hover:bg-slate-50"
              }`}
            >
              Chờ duyệt & Mới tải ảnh
            </button>
            <button
              onClick={() => {
                setDetail(null);
                setScope("all");
              }}
              className={`px-3 py-1.5 rounded-lg font-semibold transition ${
                scope === "all" ? "bg-primary text-white" : "text-slate-600 hover:bg-slate-50"
              }`}
            >
              Tất cả (gồm Đã duyệt)
            </button>
          </div>
          <button
            onClick={() => loadQueue(scope)}
            className="px-3 py-2 rounded-xl border border-slate-300 bg-white text-xs font-semibold flex items-center gap-1.5"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loadingQueue ? "animate-spin" : ""}`} /> Làm mới ({queue.length})
          </button>
          <button
            onClick={claimNext}
            className="px-4 py-2 rounded-xl bg-accent hover:bg-accent-dark text-white text-xs font-bold flex items-center gap-1.5 shadow"
          >
            <Play className="w-3.5 h-3.5" /> Nhận hồ sơ tiếp theo (N)
          </button>
        </div>
      </div>

      {msg && (
        <div className="p-3 rounded-xl bg-blue-50 border border-blue-200 text-primary-dark text-xs font-medium">
          {msg}
        </div>
      )}

      {loadingDetail && !detail && (
        <div className="p-6 rounded-2xl bg-white border border-slate-200 text-center text-sm text-slate-500">
          Đang tải ảnh học bạ và bảng điểm nhận diện...
        </div>
      )}

      {!detail ? (
        <div className="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
          <table className="w-full text-sm">
            <thead>
              <tr className="bg-slate-100 text-left text-xs text-slate-600">
                <th className="py-3 px-4">Mã hồ sơ</th>
                <th className="py-3 px-4">Họ tên thí sinh</th>
                <th className="py-3 px-4">Trạng thái & Ảnh</th>
                <th className="py-3 px-4">NV1</th>
                <th className="py-3 px-4">Mức rủi ro</th>
                <th className="py-3 px-4">Trạng thái khóa</th>
                <th className="py-3 px-4 text-right">Thao tác</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {loadingQueue && queue.length === 0 ? (
                <tr>
                  <td colSpan={7} className="py-8 text-center text-slate-400 text-sm">
                    Đang tải danh sách hồ sơ...
                  </td>
                </tr>
              ) : queue.length === 0 ? (
                <tr>
                  <td colSpan={7} className="py-8 text-center text-slate-400 text-sm">
                    Hàng đợi hiện trống.
                  </td>
                </tr>
              ) : (
                queue.map((item) => {
                  const stMeta = STATUS_BADGE_MAP[item.status] || {
                    label: item.status,
                    cls: "bg-slate-100 text-slate-700",
                  };
                  return (
                  <tr key={item.id} className="hover:bg-slate-50">
                    <td className="py-3 px-4 font-mono font-bold text-primary-dark">
                      {item.profile_code || `#${item.id}`}
                    </td>
                    <td className="py-3 px-4 font-medium">{item.full_name}</td>
                    <td className="py-3 px-4 text-xs">
                      <span className={`inline-block px-2 py-0.5 rounded-full font-semibold ${stMeta.cls}`}>
                        {stMeta.label}
                      </span>
                      <span className="ml-1.5 text-slate-500">({item.doc_count ?? 0} ảnh)</span>
                    </td>
                    <td className="py-3 px-4 text-xs">
                      {item.nv1_major ? `${item.nv1_major} (${item.nv1_score?.toFixed(2)}đ)` : "Chưa chọn NV"}
                    </td>
                    <td className="py-3 px-4 text-xs space-x-1.5">
                      {item.red_alerts > 0 && (
                        <span className="px-2 py-0.5 rounded-full bg-red-100 text-red-700 font-semibold">
                          {item.red_alerts} Đỏ
                        </span>
                      )}
                      {item.yellow_alerts > 0 && (
                        <span className="px-2 py-0.5 rounded-full bg-amber-100 text-amber-800 font-semibold">
                          {item.yellow_alerts} Vàng
                        </span>
                      )}
                      {item.red_alerts === 0 && item.yellow_alerts === 0 && (
                        <span className="text-emerald-600 font-medium">Bình thường</span>
                      )}
                    </td>
                    <td className="py-3 px-4 text-xs">
                      {item.claimed_by_me ? (
                        <span className="text-primary font-semibold">Đang giữ bởi bạn</span>
                      ) : item.is_claimed ? (
                        <span className="text-slate-400">Đang có cán bộ duyệt</span>
                      ) : (
                        <span className="text-emerald-700">Chưa ai nhận</span>
                      )}
                    </td>
                    <td className="py-3 px-4 text-right">
                      <button
                        onClick={() => openProfile(item.id)}
                        className="px-3 py-1.5 rounded-lg bg-primary-light text-primary text-xs font-semibold hover:bg-blue-100"
                      >
                        Đối soát
                      </button>
                    </td>
                  </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      ) : (
        /* Màn đối soát chi tiết */
        <div className="space-y-4">
          {/* Banner cảnh báo */}
          {detail.alerts?.length > 0 && (
            <div className="space-y-1.5">
              {detail.alerts.map((a: any) => (
                <div
                  key={a.id}
                  className={`p-3 rounded-xl border text-xs font-semibold flex items-center gap-2 ${
                    a.severity === "RED"
                      ? "bg-red-50 border-red-300 text-red-800"
                      : "bg-amber-50 border-amber-300 text-amber-900"
                  }`}
                >
                  <AlertTriangle className="w-4 h-4 shrink-0" />
                  <span>
                    [{a.code}] {a.staff_message}
                  </span>
                </div>
              ))}
            </div>
          )}

          {/* Header đối chiếu Họ tên & Lớp có ảnh cắt mini đặt cạnh thông tin khai báo */}
          <div className="bg-white rounded-2xl border border-slate-200 p-4 shadow-sm flex flex-wrap items-center justify-between gap-4">
            <div className="flex flex-wrap items-center gap-6">
              <div>
                <div className="text-[11px] text-slate-500">Hồ sơ & Họ tên khai báo</div>
                <div className="font-bold text-primary-dark text-base">
                  {detail.profile_code} — {detail.full_name}
                </div>
                <div className="text-xs text-slate-500">
                  CCCD: {detail.cccd} • KV: {detail.priority_area} • ĐT: {detail.priority_group}
                </div>
              </div>

              {activeDoc?.image_url && (
                <div className="flex items-center gap-4 border-l border-slate-200 pl-4">
                  <div>
                    <div className="text-[11px] text-slate-500">Vùng cắt Họ tên (Lớp {activeGrade})</div>
                    <BboxMiniCrop
                      imageUrl={activeDoc.image_url}
                      bbox={activeDoc.name_bbox}
                      width={150}
                      height={32}
                    />
                  </div>
                  <div>
                    <div className="text-[11px] text-slate-500">
                      Vùng cắt Lớp (
                      {(() => {
                        const m = String(activeDoc.ocr_class_name || "").match(/(10|11|12)/);
                        return m ? `Lớp ${m[1]}` : `Lớp ${activeGrade}`;
                      })()}
                      )
                    </div>
                    <BboxMiniCrop
                      imageUrl={activeDoc.image_url}
                      bbox={activeDoc.class_bbox}
                      width={85}
                      height={32}
                    />
                  </div>
                </div>
              )}
            </div>

            <button
              onClick={() => setDetail(null)}
              className="text-xs px-3 py-1.5 rounded-lg border border-slate-300 hover:bg-slate-100"
            >
              ← Quay lại danh sách
            </button>
          </div>

          {/* 2 cột: Ảnh học bạ 3 lớp có lớp phủ vùng đánh dấu | Bảng [Ảnh cắt mini] | [Máy đọc] | [Thí sinh nhập] */}
          <div className="grid lg:grid-cols-12 gap-5">
            <div className="lg:col-span-6 bg-white rounded-2xl border border-slate-200 p-4 shadow-sm">
              <div className="flex items-center justify-between mb-3">
                <div className="flex gap-1.5">
                  {[10, 11, 12].map((g) => (
                    <button
                      key={g}
                      onClick={() => setActiveGrade(g)}
                      className={`px-3 py-1.5 rounded-lg text-xs font-bold ${
                        activeGrade === g
                          ? "bg-primary text-white"
                          : "bg-slate-100 text-slate-700"
                      }`}
                    >
                      Lớp {g}
                    </button>
                  ))}
                </div>
                <button
                  onClick={() => setShowBoxes((b) => !b)}
                  className="inline-flex items-center gap-1 text-xs px-2.5 py-1 rounded border border-slate-300"
                >
                  <Eye className="w-3.5 h-3.5" />
                  {showBoxes ? "Ẩn vùng đánh dấu" : "Hiện vùng đánh dấu"}
                </button>
              </div>

              <div ref={staffImageRef} className="max-h-[600px] overflow-auto rounded-xl border border-slate-200 bg-slate-100 p-2">
                {activeDoc?.image_url ? (
                  <div className="relative">
                    <img
                      src={resolveBackendUrl(activeDoc.image_url)}
                      alt={`Học bạ lớp ${activeGrade}`}
                      className="w-full h-auto rounded"
                    />
                    {showBoxes &&
                      (activeDoc.boxes || []).map((b: any, idx: number) => (
                        <div
                          key={idx}
                          title={`${b.cls}: ${b.text} (${b.conf})`}
                          className={`absolute border pointer-events-none ${
                            b.cls === "o_diem"
                              ? "border-blue-500/70 bg-blue-400/10"
                              : b.cls === "ho_ten" || b.cls === "lop"
                              ? "border-accent bg-accent/15"
                              : "border-emerald-500/50"
                          }`}
                          style={{
                            left: `${b.bbox[0] * 100}%`,
                            top: `${b.bbox[1] * 100}%`,
                            width: `${b.bbox[2] * 100}%`,
                            height: `${b.bbox[3] * 100}%`,
                          }}
                        />
                      ))}

                    {/* Dải gióng ngang mảnh gọn nối từ tên môn học sang ô điểm đang chọn */}
                    {activeHighlight && (
                      <>
                        {(() => {
                          const leftX = activeSubjectBox ? activeSubjectBox[0] : Math.max(0.03, activeHighlight[0] - 0.35);
                          const rightX = activeHighlight[0] + activeHighlight[2];
                          const topY = activeSubjectBox ? Math.min(activeSubjectBox[1], activeHighlight[1]) : activeHighlight[1];
                          const botY = activeSubjectBox
                            ? Math.max(activeSubjectBox[1] + activeSubjectBox[3], activeHighlight[1] + activeHighlight[3])
                            : activeHighlight[1] + activeHighlight[3];
                          const yMid = (topY + botY) * 0.5;
                          const lineLeft = activeSubjectBox ? activeSubjectBox[0] + activeSubjectBox[2] : leftX;
                          const lineRight = activeHighlight[0];
                          return (
                            <>
                              <div
                                className="absolute bg-amber-300/10 border-y border-amber-400/35 pointer-events-none"
                                style={{
                                  left: `${leftX * 100}%`,
                                  top: `${topY * 100}%`,
                                  width: `${Math.max(0, rightX - leftX) * 100}%`,
                                  height: `${Math.max(0.012, botY - topY) * 100}%`,
                                }}
                              />
                              {lineRight > lineLeft && (
                                <div
                                  className="absolute border-t border-dashed border-amber-500/80 pointer-events-none"
                                  style={{
                                    left: `${lineLeft * 100}%`,
                                    top: `${yMid * 100}%`,
                                    width: `${(lineRight - lineLeft) * 100}%`,
                                    height: 0,
                                  }}
                                />
                              )}
                            </>
                          );
                        })()}
                        {activeSubjectBox && (
                          <div
                            className="absolute border-[1.5px] border-emerald-500 bg-emerald-400/15 rounded pointer-events-none"
                            style={{
                              left: `${activeSubjectBox[0] * 100}%`,
                              top: `${activeSubjectBox[1] * 100}%`,
                              width: `${activeSubjectBox[2] * 100}%`,
                              height: `${activeSubjectBox[3] * 100}%`,
                            }}
                          />
                        )}
                        <div
                          className="absolute border-[1.5px] border-amber-500 bg-amber-400/20 ring-1 ring-amber-300 rounded pointer-events-none"
                          style={{
                            left: `${activeHighlight[0] * 100}%`,
                            top: `${activeHighlight[1] * 100}%`,
                            width: `${activeHighlight[2] * 100}%`,
                            height: `${activeHighlight[3] * 100}%`,
                          }}
                        />
                      </>
                    )}
                  </div>
                ) : (
                  <div className="h-64 flex items-center justify-center text-xs text-slate-400">
                    Chưa có ảnh lớp {activeGrade}
                  </div>
                )}
              </div>
            </div>

            {/* Phải: Bảng so sánh [Ảnh cắt mini] | [Máy đọc] | [Thí sinh nhập] + Quyết định */}
            <div className="lg:col-span-6 space-y-4">
              <div className="bg-white rounded-2xl border border-slate-200 p-4 shadow-sm">
                <h3 className="font-bold text-sm text-primary-dark mb-3">
                  Đối chiếu điểm cả năm Lớp {activeGrade} (Tô màu các ô thí sinh sửa)
                </h3>
                <div className="max-h-[380px] overflow-y-auto">
                  <table className="w-full text-xs border-collapse">
                    <thead>
                      <tr className="bg-slate-100 text-slate-600">
                        <th className="py-2 px-2.5 text-left">Môn học</th>
                        <th className="py-2 px-2 text-center">Ảnh cắt mini</th>
                        <th className="py-2 px-2 text-center">Máy đọc</th>
                        <th className="py-2 px-2 text-center">Thí sinh nhập</th>
                        <th className="py-2 px-2 text-center">Độ tin cậy</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {gradeScores.map((s: any) => {
                        const diff =
                          s.ocr_cn != null &&
                          s.confirmed_cn != null &&
                          Math.abs(s.ocr_cn - s.confirmed_cn) > 0.01;
                        const isFocused = activeScoreId === s.id;
                        return (
                          <tr
                            key={s.id}
                            onClick={() => focusScoreOnReview(s)}
                            title="Bấm để sáng ô điểm và gióng ngang sang tên môn học"
                            className={`cursor-pointer transition ${
                              isFocused
                                ? "bg-amber-100/90 ring-1 ring-inset ring-amber-400 font-semibold"
                                : diff
                                ? "bg-amber-50 font-semibold hover:bg-amber-100/60"
                                : "hover:bg-slate-50"
                            }`}
                          >
                            <td className="py-1.5 px-2.5">{s.subject_name}</td>
                            <td className="py-1.5 px-2 text-center">
                              <div className="inline-flex justify-center">
                                <BboxMiniCrop
                                  imageUrl={activeDoc?.image_url}
                                  bbox={s.cell_bbox}
                                  width={64}
                                  height={26}
                                  onClick={() => focusScoreOnReview(s)}
                                />
                              </div>
                            </td>
                            <td className="py-1.5 px-2 text-center text-slate-600">
                              {s.ocr_cn ?? "—"}
                            </td>
                            <td
                              className={`py-1.5 px-2 text-center ${
                                diff ? "text-red-700 font-bold" : "text-slate-900"
                              }`}
                            >
                              {s.confirmed_cn ?? "—"}
                            </td>
                            <td className="py-1.5 px-2 text-center text-slate-500">
                              {Math.round((s.conf ?? 1) * 100)}%
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              </div>

              {/* Khung hành động duyệt */}
              <div className="bg-white rounded-2xl border border-slate-200 p-4 shadow-sm space-y-3">
                <div className="text-xs font-semibold text-slate-700">
                  Chọn nhanh lý do mẫu (khi Yêu cầu bổ sung / Từ chối):
                </div>
                <select
                  onChange={(e) => {
                    if (e.target.value) setReason(e.target.value);
                  }}
                  className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs bg-white"
                >
                  <option value="">-- Chọn lý do mẫu --</option>
                  {UPDATE_TEMPLATES.map((tpl) => (
                    <option key={tpl} value={tpl}>
                      {tpl}
                    </option>
                  ))}
                </select>
                <textarea
                  rows={2}
                  value={reason}
                  onChange={(e) => setReason(e.target.value)}
                  placeholder="Ghi chú gửi cho thí sinh..."
                  className="w-full px-3 py-2 rounded-lg border border-slate-300 text-xs"
                />
                <div className="flex flex-wrap gap-2">
                  <button
                    onClick={() => submitAction("APPROVE")}
                    className="flex-1 bg-emerald-600 hover:bg-emerald-700 text-white font-bold py-2.5 px-4 rounded-xl text-xs flex items-center justify-center gap-1.5"
                  >
                    <Check className="w-4 h-4" /> Duyệt hợp lệ (A)
                  </button>
                  <button
                    onClick={() => submitAction("NEED_UPDATE")}
                    className="flex-1 bg-amber-500 hover:bg-amber-600 text-white font-bold py-2.5 px-4 rounded-xl text-xs"
                  >
                    Yêu cầu bổ sung (R)
                  </button>
                  <button
                    onClick={() => submitAction("PROPOSE_REJECT")}
                    className="bg-red-600 hover:bg-red-700 text-white font-bold py-2.5 px-4 rounded-xl text-xs flex items-center gap-1"
                  >
                    <XCircle className="w-4 h-4" /> Đề xuất từ chối
                  </button>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
