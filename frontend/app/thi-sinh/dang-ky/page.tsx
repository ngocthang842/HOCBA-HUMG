"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import {
  API_BASE,
  apiFetch,
  getAccessToken,
  resolveBackendUrl,
} from "@/lib/api";
import {
  calcAllCombinations,
  calcCombinationScore,
  calcSubjectAverages,
  getProbabilityLabel,
  pickBestComboForMajor,
  SUBJECT_NAMES,
  SUBJECT_ORDER,
} from "@/lib/scoring";
import { BboxMiniCrop } from "@/components/BboxMiniCrop";
import {
  AlertCircle,
  ArrowDown,
  ArrowUp,
  CheckCircle2,
  FileUp,
  Loader2,
  Pencil,
  Plus,
  Trash2,
  ZoomIn,
  ZoomOut,
} from "lucide-react";

const STEP_TITLES = [
  "1. Thông tin cá nhân",
  "2. Học bạ",
  "3. Ngành & tổ hợp",
  "4. Minh chứng ưu tiên",
  "5. Xem lại & Nộp",
];

async function compressImageIfNeeded(file: File): Promise<Blob> {
  if (file.type === "application/pdf" || file.name.toLowerCase().endsWith(".pdf")) {
    return file;
  }
  return new Promise((resolve) => {
    const img = new Image();
    const url = URL.createObjectURL(file);
    img.onload = () => {
      URL.revokeObjectURL(url);
      const maxDim = 2500;
      let { width, height } = img;
      if (Math.max(width, height) > maxDim) {
        const scale = maxDim / Math.max(width, height);
        width = Math.round(width * scale);
        height = Math.round(height * scale);
      }
      const canvas = document.createElement("canvas");
      canvas.width = width;
      canvas.height = height;
      const ctx = canvas.getContext("2d");
      if (!ctx) {
        resolve(file);
        return;
      }
      ctx.drawImage(img, 0, 0, width, height);
      canvas.toBlob(
        (blob) => resolve(blob || file),
        "image/jpeg",
        0.85
      );
    };
    img.onerror = () => resolve(file);
    img.src = url;
  });
}

export default function CandidateWizardPage() {
  const router = useRouter();
  const [step, setStep] = useState(1);
  const [loading, setLoading] = useState(true);
  const [savingHint, setSavingHint] = useState("");
  const [errorMsg, setErrorMsg] = useState("");
  const [profile, setProfile] = useState<any>(null);

  // Catalogs
  const [majors, setMajors] = useState<any[]>([]);
  const [provinces, setProvinces] = useState<any[]>([]);
  const [communes, setCommunes] = useState<any[]>([]);
  const [highSchools, setHighSchools] = useState<any[]>([]);

  // Step 1 state
  const [form, setForm] = useState({
    full_name: "",
    dob: "",
    gender: "Nam",
    cccd: "",
    ethnicity: "Kinh",
    phone: "",
    parent_phone: "",
    email: "",
    province_code: "01",
    province_name: "Thành phố Hà Nội",
    commune_code: "",
    commune_name: "",
    address_detail: "",
    high_school_10_code: "",
    high_school_10_name: "",
    high_school_11_code: "",
    high_school_11_name: "",
    high_school_12_code: "",
    high_school_12_name: "",
    priority_area: "KV3",
    priority_group: "NONE",
    graduation_year: 2026,
    conduct_10: "Tốt",
    conduct_11: "Tốt",
    conduct_12: "Tốt",
  });

  // Step 2 state
  const [activeGrade, setActiveGrade] = useState<number>(10);
  const [readingGrade, setReadingGrade] = useState<number | null>(null);
  const [zoom, setZoom] = useState<number>(1);
  const [activeHighlight, setActiveHighlight] = useState<number[] | null>(null);
  const imageContainerRef = useRef<HTMLDivElement | null>(null);
  const [localScores, setLocalScores] = useState<
    Record<number, Record<string, { cn: string; needs_check?: boolean; is_edited?: boolean; cell_bbox?: number[] | null }>>
  >({ 10: {}, 11: {}, 12: {} });

  // Step 3 state
  const [wishes, setWishes] = useState<{ major_code: string; combo_code: string }[]>([]);
  const [majorSearch, setMajorSearch] = useState("");
  const [dragIdx, setDragIdx] = useState<number | null>(null);

  // Step 4 & 5 state
  const [proofs, setProofs] = useState<{ proof_type: string; file_name: string; object_key: string }[]>([]);
  const [declaration, setDeclaration] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  const dirtyRef = useRef(false);

  useEffect(() => {
    if (!getAccessToken()) {
      router.push("/dang-nhap");
      return;
    }
    Promise.all([
      apiFetch("/candidate/profile"),
      apiFetch("/public/majors"),
      apiFetch("/public/locations"),
    ])
      .then(([prof, majRes, locRes]) => {
        hydrateProfile(prof);
        setMajors(majRes.items || []);
        setProvinces(locRes.provinces || []);
        setCommunes(locRes.communes || []);
        setHighSchools(locRes.high_schools || []);
      })
      .catch((e) => setErrorMsg(e.message))
      .finally(() => setLoading(false));
  }, [router]);

  function hydrateProfile(prof: any) {
    setProfile(prof);
    setStep(prof.current_step || 1);
    setForm({
      full_name: prof.full_name || "",
      dob: prof.dob || "",
      gender: prof.gender || "Nam",
      cccd: prof.cccd || "",
      ethnicity: prof.ethnicity || "Kinh",
      phone: prof.phone || "",
      parent_phone: prof.parent_phone || "",
      email: prof.email || "",
      province_code: prof.province_code || "01",
      province_name: prof.province_name || "Thành phố Hà Nội",
      commune_code: prof.commune_code || "",
      commune_name: prof.commune_name || "",
      address_detail: prof.address_detail || "",
      high_school_10_code: prof.high_school_10_code || "",
      high_school_10_name: prof.high_school_10_name || "",
      high_school_11_code: prof.high_school_11_code || "",
      high_school_11_name: prof.high_school_11_name || "",
      high_school_12_code: prof.high_school_12_code || "",
      high_school_12_name: prof.high_school_12_name || "",
      priority_area: prof.priority_area || "KV3",
      priority_group: prof.priority_group || "NONE",
      graduation_year: prof.graduation_year || 2026,
      conduct_10: prof.conduct_10 || "Tốt",
      conduct_11: prof.conduct_11 || "Tốt",
      conduct_12: prof.conduct_12 || "Tốt",
    });
    const scoreMap: Record<number, Record<string, any>> = { 10: {}, 11: {}, 12: {} };
    for (const s of prof.scores || []) {
      scoreMap[s.grade_level] = scoreMap[s.grade_level] || {};
      scoreMap[s.grade_level][s.subject_code] = {
        cn: s.cn != null ? String(s.cn) : "",
        needs_check: s.needs_check,
        is_edited: s.is_edited,
        cell_bbox: s.cell_bbox,
      };
    }
    setLocalScores(scoreMap);
    setWishes(
      (prof.wishes || []).map((w: any) => ({
        major_code: w.major_code,
        combo_code: w.combo_code,
      }))
    );
    setProofs(
      (prof.proofs || []).map((p: any) => ({
        proof_type: p.proof_type,
        file_name: p.file_name,
        object_key: p.object_key,
      }))
    );
    setDeclaration(Boolean(prof.declaration_accepted));
  }

  // Auto-save draft every 3 seconds when dirty
  useEffect(() => {
    const interval = setInterval(() => {
      if (!dirtyRef.current || !profile) return;
      dirtyRef.current = false;
      saveDraftSilent(step);
    }, 3000);
    return () => clearInterval(interval);
  });

  async function saveDraftSilent(nextStep?: number) {
    try {
      setSavingHint("Đang tự động lưu nháp...");
      const res = await apiFetch("/candidate/profile", {
        method: "PUT",
        body: JSON.stringify({
          ...form,
          current_step: nextStep ?? step,
          wishes,
          proofs,
          declaration_accepted: declaration,
        }),
      });
      setProfile(res);
      setSavingHint("Đã lưu nháp");
    } catch (e: any) {
      setErrorMsg(e.message);
      setSavingHint("");
    }
  }

  function updateFormField(key: string, value: any) {
    dirtyRef.current = true;
    setForm((prev) => ({ ...prev, [key]: value }));
  }

  function handleSelectHighSchool(grade: 10 | 11 | 12, code: string) {
    const hs = highSchools.find((h) => h.code === code);
    dirtyRef.current = true;
    setForm((prev) => {
      const next: any = {
        ...prev,
        [`high_school_${grade}_code`]: code,
        [`high_school_${grade}_name`]: hs ? hs.name : "",
      };
      if (grade === 12 && hs) {
        next.priority_area = hs.priority_area;
      }
      return next;
    });
  }

  async function handleTranscriptUpload(grade: number, file: File) {
    setErrorMsg("");
    setReadingGrade(grade);
    setActiveGrade(grade);
    try {
      const processedBlob = await compressImageIfNeeded(file);
      const isPdf = file.type === "application/pdf" || file.name.toLowerCase().endsWith(".pdf");
      const contentType = isPdf ? "application/pdf" : "image/jpeg";
      const fileName = isPdf ? file.name : `hocba_lop${grade}.jpg`;

      const presign = await apiFetch("/candidate/uploads/presign", {
        method: "POST",
        body: JSON.stringify({
          kind: "transcript",
          grade_level: grade,
          file_name: fileName,
          content_type: contentType,
        }),
      });

      const uploadUrl = resolveBackendUrl(presign.upload_url);
      const putRes = await fetch(uploadUrl, {
        method: "PUT",
        headers: { "Content-Type": contentType },
        body: processedBlob,
      });
      if (!putRes.ok) {
        const err = await putRes.json().catch(() => ({}));
        throw new Error(err.detail || "Không thể tải tệp lên");
      }

      const job = await apiFetch("/candidate/transcripts", {
        method: "POST",
        body: JSON.stringify({ grade_level: grade, object_key: presign.object_key }),
      });

      // Poll status every 600ms until done
      for (let i = 0; i < 30; i++) {
        await new Promise((r) => setTimeout(r, 600));
        const st = await apiFetch(`/candidate/transcripts/${job.job_id}/status`);
        if (st.status === "done") break;
        if (st.status === "failed") throw new Error(st.error_msg || "Không đọc được ảnh học bạ");
      }

      const updated = await apiFetch("/candidate/profile");
      hydrateProfile(updated);
      setStep(2);
    } catch (e: any) {
      setErrorMsg(e.message);
    } finally {
      setReadingGrade(null);
    }
  }

  async function handleEnableManual(grade: number) {
    try {
      const updated = await apiFetch(`/candidate/transcripts/manual?grade_level=${grade}`, {
        method: "POST",
      });
      hydrateProfile(updated);
      setStep(2);
    } catch (e: any) {
      setErrorMsg(e.message);
    }
  }

  async function handleScoreChange(grade: number, subj: string, rawVal: string) {
    const prevCell = localScores[grade]?.[subj] || { cn: "" };
    setLocalScores((prev) => ({
      ...prev,
      [grade]: {
        ...(prev[grade] || {}),
        [subj]: { ...prevCell, cn: rawVal, is_edited: true, needs_check: false },
      },
    }));

    const cleaned = rawVal.trim().replace(",", ".");
    if (cleaned === "") return;
    const num = Number(cleaned);
    if (Number.isNaN(num) || num < 0 || num > 10) return;

    try {
      const updated = await apiFetch("/candidate/scores", {
        method: "PUT",
        body: JSON.stringify({
          items: [{ grade_level: grade, subject_code: subj, cn: num }],
        }),
      });
      setProfile(updated);
    } catch (e: any) {
      setErrorMsg(e.message);
    }
  }

  function focusRegionOnImage(bbox: number[] | null | undefined) {
    if (!bbox || bbox.length !== 4) return;
    setActiveHighlight(bbox);
    setZoom(1.35);
    if (imageContainerRef.current) {
      const el = imageContainerRef.current;
      const targetTop = Math.max(0, bbox[1] * el.scrollHeight - el.clientHeight / 2);
      el.scrollTo({ top: targetTop, behavior: "smooth" });
    }
  }

  // Computed scores & combos for Step 2 & Step 3
  const numericScores = useMemo(() => {
    const out: Record<number, Record<string, number | null>> = { 10: {}, 11: {}, 12: {} };
    for (const g of [10, 11, 12]) {
      for (const s of SUBJECT_ORDER) {
        const v = localScores[g]?.[s]?.cn?.trim().replace(",", ".");
        const n = v ? Number(v) : NaN;
        out[g][s] = !Number.isNaN(n) && n >= 0 && n <= 10 ? n : null;
      }
    }
    return out;
  }, [localScores]);

  const subjectAvgs = useMemo(() => calcSubjectAverages(numericScores), [numericScores]);

  const allCombos = useMemo(
    () =>
      calcAllCombinations(
        subjectAvgs,
        form.priority_area,
        form.priority_group,
        form.conduct_10,
        form.conduct_11,
        form.conduct_12,
        undefined,
        true
      ),
    [subjectAvgs, form]
  );

  const recommendedMajors = useMemo(() => {
    const list: any[] = [];
    for (const m of majors) {
      const best = pickBestComboForMajor(
        m.combos || [],
        subjectAvgs,
        form.priority_area,
        form.priority_group,
        form.conduct_10,
        form.conduct_11,
        form.conduct_12
      );
      if (best && best.is_eligible && best.total_score >= m.benchmark) {
        list.push({ ...m, best, diff: Number((best.total_score - m.benchmark).toFixed(2)) });
      }
    }
    list.sort((a, b) => b.diff - a.diff);
    return list.slice(0, 5);
  }, [majors, subjectAvgs, form]);

  function addWishByMajor(majorCode: string) {
    const m = majors.find((x) => x.code === majorCode);
    if (!m) return;
    if (wishes.some((w) => w.major_code === majorCode)) return;
    const best = pickBestComboForMajor(
      m.combos || [],
      subjectAvgs,
      form.priority_area,
      form.priority_group,
      form.conduct_10,
      form.conduct_11,
      form.conduct_12
    );
    const defaultCombo = best?.combo_code || m.combos?.[0] || "A00";
    dirtyRef.current = true;
    setWishes((prev) => [...prev, { major_code: majorCode, combo_code: defaultCombo }]);
  }

  function moveWish(idx: number, dir: -1 | 1) {
    const target = idx + dir;
    if (target < 0 || target >= wishes.length) return;
    dirtyRef.current = true;
    setWishes((prev) => {
      const copy = [...prev];
      const [item] = copy.splice(idx, 1);
      copy.splice(target, 0, item);
      return copy;
    });
  }

  async function handleProofUpload(file: File, proofType: string) {
    try {
      const isPdf = file.type === "application/pdf" || file.name.toLowerCase().endsWith(".pdf");
      const contentType = isPdf ? "application/pdf" : "image/jpeg";
      const blob = isPdf ? file : await compressImageIfNeeded(file);
      const presign = await apiFetch("/candidate/uploads/presign", {
        method: "POST",
        body: JSON.stringify({
          kind: "proof",
          file_name: file.name,
          content_type: contentType,
        }),
      });
      const putRes = await fetch(resolveBackendUrl(presign.upload_url), {
        method: "PUT",
        headers: { "Content-Type": contentType },
        body: blob,
      });
      if (!putRes.ok) throw new Error("Tải minh chứng chưa thành công");
      const nextProofs = [
        ...proofs,
        { proof_type: proofType, file_name: file.name, object_key: presign.object_key },
      ];
      setProofs(nextProofs);
      dirtyRef.current = true;
    } catch (e: any) {
      setErrorMsg(e.message);
    }
  }

  async function handleSubmitApplication() {
    setErrorMsg("");
    setSubmitting(true);
    try {
      await saveDraftSilent(5);
      await apiFetch("/candidate/submit", {
        method: "POST",
        body: JSON.stringify({
          declaration_accepted: declaration,
          turnstile_token: "turnstile-verified-client",
        }),
      });
      router.push("/thi-sinh/ho-so");
    } catch (e: any) {
      setErrorMsg(e.message);
    } finally {
      setSubmitting(false);
    }
  }

  if (loading) {
    return (
      <div className="max-w-5xl mx-auto p-10 text-center text-slate-600">
        Đang tải hồ sơ xét tuyển của bạn...
      </div>
    );
  }

  const activeDoc = (profile?.documents || []).find((d: any) => d.grade_level === activeGrade);
  const filteredCommunes = communes.filter((c) => c.province_code === form.province_code);
  const filteredMajors = majors.filter(
    (m) =>
      !majorSearch.trim() ||
      m.name.toLowerCase().includes(majorSearch.toLowerCase()) ||
      m.code.toLowerCase().includes(majorSearch.toLowerCase())
  );

  return (
    <div className="max-w-7xl mx-auto px-4 py-6 space-y-5">
      {/* Stepper Header */}
      <div className="bg-white rounded-2xl border border-slate-200 p-4 md:p-5 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
          <div>
            <h1 className="text-lg md:text-xl font-bold text-primary-dark">
              Đăng ký xét tuyển học bạ THPT năm 2026
            </h1>
            <p className="text-xs text-slate-500">
              {profile?.profile_code ? `Mã hồ sơ: ${profile.profile_code}` : "Bản nháp tự động lưu mỗi 3 giây"}
            </p>
          </div>
          {savingHint && <span className="text-xs text-emerald-700 font-medium">{savingHint}</span>}
        </div>

        <div className="grid grid-cols-2 md:grid-cols-5 gap-2">
          {STEP_TITLES.map((title, idx) => {
            const sNum = idx + 1;
            const active = step === sNum;
            const done = step > sNum;
            return (
              <button
                key={sNum}
                onClick={() => {
                  setStep(sNum);
                  saveDraftSilent(sNum);
                }}
                className={`text-left px-3 py-2.5 rounded-xl text-xs font-semibold border transition ${
                  active
                    ? "bg-primary text-white border-primary shadow-sm"
                    : done
                    ? "bg-primary-light text-primary border-blue-200"
                    : "bg-slate-50 text-slate-600 border-slate-200 hover:bg-slate-100"
                }`}
              >
                {title}
              </button>
            );
          })}
        </div>
      </div>

      {errorMsg && (
        <div className="p-3.5 rounded-xl bg-red-50 border border-red-200 text-red-700 text-sm flex items-center gap-2">
          <AlertCircle className="w-4 h-4 shrink-0" />
          <span>{errorMsg}</span>
        </div>
      )}

      {/* BƯỚC 1: THÔNG TIN CÁ NHÂN */}
      {step === 1 && (
        <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm space-y-6">
          <h2 className="font-bold text-lg text-primary-dark">Bước 1: Thông tin cá nhân & Trường THPT</h2>

          <div className="grid md:grid-cols-3 gap-4">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Họ và tên (như trên CCCD & Học bạ) *</label>
              <input
                value={form.full_name}
                onChange={(e) => updateFormField("full_name", e.target.value)}
                placeholder="Nguyễn Văn An"
                className="w-full px-3.5 py-2 rounded-xl border border-slate-300 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Ngày sinh *</label>
              <input
                type="date"
                value={form.dob}
                onChange={(e) => updateFormField("dob", e.target.value)}
                className="w-full px-3.5 py-2 rounded-xl border border-slate-300 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Giới tính</label>
              <select
                value={form.gender}
                onChange={(e) => updateFormField("gender", e.target.value)}
                className="w-full px-3.5 py-2 rounded-xl border border-slate-300 text-sm bg-white"
              >
                <option value="Nam">Nam</option>
                <option value="Nữ">Nữ</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Số CCCD (12 chữ số) *</label>
              <input
                value={form.cccd}
                onChange={(e) => updateFormField("cccd", e.target.value)}
                maxLength={12}
                placeholder="001208xxxxxx"
                className="w-full px-3.5 py-2 rounded-xl border border-slate-300 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Dân tộc</label>
              <input
                value={form.ethnicity}
                onChange={(e) => updateFormField("ethnicity", e.target.value)}
                className="w-full px-3.5 py-2 rounded-xl border border-slate-300 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Email liên hệ *</label>
              <input
                type="email"
                value={form.email}
                onChange={(e) => updateFormField("email", e.target.value)}
                className="w-full px-3.5 py-2 rounded-xl border border-slate-300 text-sm"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Số điện thoại thí sinh *</label>
              <input
                value={form.phone}
                onChange={(e) => updateFormField("phone", e.target.value)}
                placeholder="098xxxxxxx"
                className="w-full px-3.5 py-2 rounded-xl border border-slate-300 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Số điện thoại phụ huynh</label>
              <input
                value={form.parent_phone}
                onChange={(e) => updateFormField("parent_phone", e.target.value)}
                placeholder="091xxxxxxx"
                className="w-full px-3.5 py-2 rounded-xl border border-slate-300 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Năm tốt nghiệp THPT</label>
              <input
                type="number"
                value={form.graduation_year}
                onChange={(e) => updateFormField("graduation_year", Number(e.target.value))}
                className="w-full px-3.5 py-2 rounded-xl border border-slate-300 text-sm"
              />
            </div>
          </div>

          {/* Địa chỉ 2 cấp Tỉnh -> Phường/Xã */}
          <div className="grid md:grid-cols-3 gap-4 pt-2 border-t border-slate-100">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Tỉnh / Thành phố thường trú</label>
              <select
                value={form.province_code}
                onChange={(e) => {
                  const p = provinces.find((x) => x.code === e.target.value);
                  updateFormField("province_code", e.target.value);
                  updateFormField("province_name", p?.name || "");
                }}
                className="w-full px-3.5 py-2 rounded-xl border border-slate-300 text-sm bg-white"
              >
                {provinces.map((p) => (
                  <option key={p.code} value={p.code}>
                    {p.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Phường / Xã (danh mục 2 cấp)</label>
              <select
                value={form.commune_code}
                onChange={(e) => {
                  const c = filteredCommunes.find((x) => x.code === e.target.value);
                  updateFormField("commune_code", e.target.value);
                  updateFormField("commune_name", c?.name || "");
                }}
                className="w-full px-3.5 py-2 rounded-xl border border-slate-300 text-sm bg-white"
              >
                <option value="">-- Chọn Phường / Xã --</option>
                {filteredCommunes.map((c) => (
                  <option key={c.code} value={c.code}>
                    {c.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Số nhà, thôn/tổ dân phố</label>
              <input
                value={form.address_detail}
                onChange={(e) => updateFormField("address_detail", e.target.value)}
                placeholder="Số 18 Phố Viên"
                className="w-full px-3.5 py-2 rounded-xl border border-slate-300 text-sm"
              />
            </div>
          </div>

          {/* Trường THPT 3 năm -> Tự động suy ra Khu vực ưu tiên */}
          <div className="grid md:grid-cols-3 gap-4 pt-2 border-t border-slate-100">
            {([10, 11, 12] as const).map((g) => (
              <div key={g}>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Trường THPT Lớp {g}
                </label>
                <select
                  value={(form as any)[`high_school_${g}_code`]}
                  onChange={(e) => handleSelectHighSchool(g, e.target.value)}
                  className="w-full px-3.5 py-2 rounded-xl border border-slate-300 text-sm bg-white"
                >
                  <option value="">-- Chọn trường THPT --</option>
                  {highSchools.map((hs) => (
                    <option key={hs.code} value={hs.code}>
                      {hs.name} ({hs.priority_area})
                    </option>
                  ))}
                </select>
              </div>
            ))}
          </div>

          {/* Ưu tiên & Hạnh kiểm 3 năm */}
          <div className="grid grid-cols-2 md:grid-cols-5 gap-4 pt-2 border-t border-slate-100">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Khu vực ưu tiên (tự động từ trường)
              </label>
              <select
                value={form.priority_area}
                onChange={(e) => updateFormField("priority_area", e.target.value)}
                className="w-full px-3 py-2 rounded-xl border border-primary/40 bg-primary-light/50 text-sm font-semibold text-primary-dark"
              >
                <option value="KV1">KV1 (+0,75)</option>
                <option value="KV2-NT">KV2-NT (+0,50)</option>
                <option value="KV2">KV2 (+0,25)</option>
                <option value="KV3">KV3 (0,00)</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Đối tượng ưu tiên</label>
              <select
                value={form.priority_group}
                onChange={(e) => updateFormField("priority_group", e.target.value)}
                className="w-full px-3 py-2 rounded-xl border border-slate-300 text-sm bg-white"
              >
                <option value="NONE">Không thuộc diện ưu tiên</option>
                <option value="UT1">Nhóm UT1 (+2,00)</option>
                <option value="UT2">Nhóm UT2 (+1,00)</option>
              </select>
            </div>
            {([10, 11, 12] as const).map((g) => (
              <div key={g}>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Hạnh kiểm lớp {g}
                </label>
                <select
                  value={(form as any)[`conduct_${g}`]}
                  onChange={(e) => updateFormField(`conduct_${g}`, e.target.value)}
                  className="w-full px-3 py-2 rounded-xl border border-slate-300 text-sm bg-white"
                >
                  <option value="Tốt">Tốt</option>
                  <option value="Khá">Khá</option>
                  <option value="Trung bình">Trung bình</option>
                  <option value="Yếu">Yếu</option>
                </select>
              </div>
            ))}
          </div>

          <div className="flex justify-end">
            <button
              onClick={async () => {
                await saveDraftSilent(2);
                setStep(2);
              }}
              className="bg-primary hover:bg-primary-dark text-white font-semibold px-6 py-2.5 rounded-xl transition"
            >
              Lưu & Tiếp tục Bước 2 →
            </button>
          </div>
        </div>
      )}

      {/* BƯỚC 2: HỌC BẠ (ĐỐI CHIẾU 2 TẦNG BẰNG Ô ẢNH CẮT MINI <canvas>) */}
      {step === 2 && (
        <div className="space-y-4">
          {/* 3 thẻ Lớp 10 / Lớp 11 / Lớp 12 */}
          <div className="grid md:grid-cols-3 gap-4">
            {[10, 11, 12].map((g) => {
              const doc = (profile?.documents || []).find((d: any) => d.grade_level === g);
              const isReading = readingGrade === g;
              return (
                <div
                  key={g}
                  onClick={() => setActiveGrade(g)}
                  className={`p-4 rounded-2xl border bg-white cursor-pointer transition ${
                    activeGrade === g
                      ? "border-primary ring-2 ring-primary/20 shadow-sm"
                      : "border-slate-200 hover:border-slate-300"
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <div className="font-bold text-primary-dark">Học bạ Lớp {g}</div>
                    {doc?.image_url ? (
                      <span className="text-xs px-2 py-0.5 rounded-full bg-emerald-100 text-emerald-800 font-medium">
                        Đã tải ảnh
                      </span>
                    ) : doc?.manual_entry ? (
                      <span className="text-xs px-2 py-0.5 rounded-full bg-amber-100 text-amber-800 font-medium">
                        Đang nhập tay
                      </span>
                    ) : (
                      <span className="text-xs px-2 py-0.5 rounded-full bg-slate-100 text-slate-600">
                        Chưa có ảnh
                      </span>
                    )}
                  </div>

                  {isReading ? (
                    <div className="mt-3 py-3 px-3 rounded-xl bg-primary-light text-primary text-xs font-semibold flex items-center gap-2">
                      <Loader2 className="w-4 h-4 animate-spin" />
                      <span>Đang đọc học bạ...</span>
                    </div>
                  ) : (
                    <div className="mt-3 flex flex-wrap items-center gap-2">
                      <label className="inline-flex items-center gap-1.5 bg-primary hover:bg-primary-dark text-white text-xs font-semibold px-3 py-2 rounded-lg cursor-pointer transition">
                        <FileUp className="w-3.5 h-3.5" />
                        <span>{doc?.image_url ? "Tải ảnh khác" : "Tải ảnh học bạ"}</span>
                        <input
                          type="file"
                          accept="image/jpeg,image/png,image/webp,application/pdf"
                          className="hidden"
                          onChange={(e) => {
                            const f = e.target.files?.[0];
                            if (f) handleTranscriptUpload(g, f);
                          }}
                        />
                      </label>
                      {!doc?.image_url && (
                        <button
                          type="button"
                          onClick={(e) => {
                            e.stopPropagation();
                            handleEnableManual(g);
                          }}
                          className="text-xs px-3 py-2 rounded-lg border border-slate-300 text-slate-700 hover:bg-slate-50"
                        >
                          Nhập tay
                        </button>
                      )}
                    </div>
                  )}
                </div>
              );
            })}
          </div>

          {/* Thông báo thân thiện nếu lệch họ tên / nhầm lớp */}
          {profile?.alerts?.length > 0 && (
            <div className="space-y-2">
              {profile.alerts.map((al: any, idx: number) => (
                <div
                  key={idx}
                  className="p-3.5 rounded-xl bg-amber-50 border border-amber-300 text-amber-900 text-sm flex items-center gap-2"
                >
                  <AlertCircle className="w-4 h-4 text-amber-600 shrink-0" />
                  <span>{al.message}</span>
                </div>
              ))}
            </div>
          )}

          {/* Banner hướng dẫn tự điền */}
          <div className="p-3.5 rounded-xl bg-blue-50 border border-blue-200 text-primary-dark text-sm font-medium">
            Hệ thống đã tự điền điểm, bạn vui lòng kiểm tra lại từng ô bên dưới. Ngay cạnh mỗi ô điểm là ảnh cắt trực tiếp từ học bạ để bạn đối chiếu nhanh!
          </div>

          {/* Bố cục 2 cột: Trái Ảnh học bạ (Tầng 2) | Phải Bảng điểm có ô ảnh cắt mini (Tầng 1) */}
          <div className="grid lg:grid-cols-12 gap-5">
            {/* Cột trái: Ảnh học bạ gốc */}
            <div className="lg:col-span-5 bg-white rounded-2xl border border-slate-200 p-4 shadow-sm flex flex-col">
              <div className="flex items-center justify-between mb-3">
                <span className="font-bold text-sm text-primary-dark">
                  Ảnh học bạ Lớp {activeGrade}
                </span>
                <div className="flex items-center gap-1.5">
                  <button
                    type="button"
                    onClick={() => setZoom((z) => Math.max(0.8, Number((z - 0.2).toFixed(2))))}
                    className="p-1.5 rounded border border-slate-200 hover:bg-slate-100"
                    title="Thu nhỏ"
                  >
                    <ZoomOut className="w-4 h-4" />
                  </button>
                  <span className="text-xs font-mono w-12 text-center">{Math.round(zoom * 100)}%</span>
                  <button
                    type="button"
                    onClick={() => setZoom((z) => Math.min(2.2, Number((z + 0.2).toFixed(2))))}
                    className="p-1.5 rounded border border-slate-200 hover:bg-slate-100"
                    title="Phóng to"
                  >
                    <ZoomIn className="w-4 h-4" />
                  </button>
                </div>
              </div>

              <div
                ref={imageContainerRef}
                className="flex-1 max-h-[640px] overflow-auto rounded-xl border border-slate-200 bg-slate-100 p-2"
              >
                {activeDoc?.image_url ? (
                  <div
                    className="relative origin-top-left transition-transform"
                    style={{ width: `${zoom * 100}%` }}
                  >
                    <img
                      src={resolveBackendUrl(activeDoc.image_url)}
                      alt={`Học bạ lớp ${activeGrade}`}
                      className="w-full h-auto rounded"
                    />
                    {activeHighlight && (
                      <div
                        className="absolute border-2 border-accent bg-accent/20 rounded pointer-events-none"
                        style={{
                          left: `${activeHighlight[0] * 100}%`,
                          top: `${activeHighlight[1] * 100}%`,
                          width: `${activeHighlight[2] * 100}%`,
                          height: `${activeHighlight[3] * 100}%`,
                        }}
                      />
                    )}
                  </div>
                ) : (
                  <div className="h-72 flex items-center justify-center text-xs text-slate-500 text-center px-4">
                    Hãy chọn &ldquo;Tải ảnh học bạ&rdquo; ở thẻ Lớp {activeGrade} phía trên để xem ảnh và tự động điền điểm.
                  </div>
                )}
              </div>

              {/* Đối chiếu nhanh Họ tên & Lớp bằng ảnh cắt mini */}
              {activeDoc?.image_url && (
                <div className="mt-3 pt-3 border-t border-slate-200 grid grid-cols-2 gap-3 text-xs">
                  <div className="space-y-1">
                    <div className="text-slate-500">Họ tên trên trang Lớp {activeGrade}:</div>
                    <div className="font-semibold text-slate-800">{activeDoc.detected_name || form.full_name}</div>
                    <BboxMiniCrop
                      imageUrl={activeDoc.image_url}
                      bbox={activeDoc.student_name_bbox}
                      width={150}
                      height={32}
                      onClick={() => focusRegionOnImage(activeDoc.student_name_bbox)}
                    />
                  </div>
                  <div className="space-y-1">
                    <div className="text-slate-500">Lớp ghi trên trang:</div>
                    <div className="font-semibold text-slate-800">{activeDoc.detected_class || `Lớp ${activeGrade}`}</div>
                    <BboxMiniCrop
                      imageUrl={activeDoc.image_url}
                      bbox={activeDoc.class_bbox}
                      width={90}
                      height={32}
                      onClick={() => focusRegionOnImage(activeDoc.class_bbox)}
                    />
                  </div>
                </div>
              )}
            </div>

            {/* Cột phải: Bảng 13 môn x 3 lớp + Ảnh cắt mini cạnh ô điểm + cột ĐTB */}
            <div className="lg:col-span-7 bg-white rounded-2xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
              <div className="flex items-center justify-between mb-3">
                <h3 className="font-bold text-sm text-primary-dark">
                  Bảng điểm cả năm 13 môn (kèm ảnh cắt đối chiếu Lớp {activeGrade})
                </h3>
                <span className="text-[11px] text-slate-500">
                  Viền vàng: Vui lòng kiểm tra lại ô này
                </span>
              </div>

              <table className="w-full text-xs md:text-sm border-collapse">
                <thead>
                  <tr className="bg-slate-100 text-slate-700">
                    <th className="py-2.5 px-2.5 text-left rounded-tl-lg">Môn học</th>
                    <th className="py-2.5 px-2 text-center">Ảnh gốc L{activeGrade}</th>
                    <th className="py-2.5 px-2 text-center">Lớp 10</th>
                    <th className="py-2.5 px-2 text-center">Lớp 11</th>
                    <th className="py-2.5 px-2 text-center">Lớp 12</th>
                    <th className="py-2.5 px-2 text-center rounded-tr-lg">ĐTB</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200">
                  {SUBJECT_ORDER.map((subj) => {
                    const activeCell = localScores[activeGrade]?.[subj];
                    return (
                      <tr key={subj} className="hover:bg-slate-50">
                        <td className="py-2 px-2.5 font-medium text-slate-800">
                          {SUBJECT_NAMES[subj]}
                        </td>
                        <td className="py-1.5 px-2 text-center">
                          <div className="inline-flex justify-center">
                            <BboxMiniCrop
                              imageUrl={activeDoc?.image_url}
                              bbox={activeCell?.cell_bbox}
                              width={68}
                              height={28}
                              onClick={() => focusRegionOnImage(activeCell?.cell_bbox)}
                            />
                          </div>
                        </td>
                        {[10, 11, 12].map((g) => {
                          const cell = localScores[g]?.[subj];
                          const docG = (profile?.documents || []).find((d: any) => d.grade_level === g);
                          return (
                            <td key={g} className="py-1.5 px-1.5 text-center">
                              <div className="relative inline-flex items-center">
                                <input
                                  type="number"
                                  step="0.1"
                                  min="0"
                                  max="10"
                                  value={cell?.cn ?? ""}
                                  title={cell?.needs_check ? "Vui lòng kiểm tra lại ô này" : ""}
                                  onFocus={() => {
                                    setActiveGrade(g);
                                    if (docG?.image_url && cell?.cell_bbox) {
                                      focusRegionOnImage(cell.cell_bbox);
                                    }
                                  }}
                                  onChange={(e) => handleScoreChange(g, subj, e.target.value)}
                                  placeholder="—"
                                  className={`w-16 text-center px-1.5 py-1 rounded-lg border text-sm transition ${
                                    cell?.needs_check
                                      ? "border-2 border-amber-400 bg-amber-50 font-semibold"
                                      : "border-slate-300 focus:border-primary"
                                  }`}
                                />
                                {cell?.is_edited && (
                                  <span title="Đã chỉnh sửa" className="ml-1 text-primary">
                                    <Pencil className="w-3 h-3" />
                                  </span>
                                )}
                              </div>
                            </td>
                          );
                        })}
                        <td className="py-2 px-2 text-center font-bold text-primary">
                          {subjectAvgs[subj] !== undefined ? subjectAvgs[subj].toFixed(2) : "—"}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>

              <div className="mt-5 flex justify-between">
                <button
                  onClick={() => setStep(1)}
                  className="px-4 py-2 rounded-xl border border-slate-300 text-sm font-medium"
                >
                  ← Quay lại Bước 1
                </button>
                <button
                  onClick={async () => {
                    await saveDraftSilent(3);
                    setStep(3);
                  }}
                  className="bg-primary hover:bg-primary-dark text-white font-semibold px-6 py-2.5 rounded-xl text-sm transition"
                >
                  Tiếp tục Chọn ngành & tổ hợp →
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* BƯỚC 3: NGÀNH & TỔ HỢP */}
      {step === 3 && (
        <div className="space-y-5">
          <div className="grid lg:grid-cols-12 gap-5">
            {/* Trái: Chọn nguyện vọng (kéo thả đổi thứ tự) */}
            <div className="lg:col-span-7 bg-white rounded-2xl border border-slate-200 p-5 shadow-sm space-y-4">
              <h2 className="font-bold text-lg text-primary-dark">
                Bước 3: Đăng ký nguyện vọng ngành & tổ hợp
              </h2>

              {/* Combobox tìm ngành */}
              <div className="p-3.5 rounded-xl bg-surface border border-slate-200 space-y-2">
                <label className="block text-xs font-semibold text-slate-700">
                  Tìm và thêm ngành xét tuyển (45 ngành MDA):
                </label>
                <input
                  value={majorSearch}
                  onChange={(e) => setMajorSearch(e.target.value)}
                  placeholder="Gõ tên ngành hoặc mã ngành (VD: Công nghệ thông tin, 7480201)..."
                  className="w-full px-3 py-2 rounded-lg border border-slate-300 text-sm bg-white"
                />
                <div className="max-h-40 overflow-y-auto divide-y divide-slate-100 bg-white rounded-lg border border-slate-200">
                  {filteredMajors.slice(0, 12).map((m) => (
                    <div
                      key={m.code}
                      className="px-3 py-2 flex items-center justify-between text-xs hover:bg-slate-50"
                    >
                      <div>
                        <span className="font-mono font-bold text-primary mr-2">{m.code}</span>
                        <span className="font-medium text-slate-800">{m.name}</span>
                        <span className="text-slate-400 ml-2">(Chuẩn TK: {m.benchmark})</span>
                      </div>
                      <button
                        type="button"
                        onClick={() => addWishByMajor(m.code)}
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-primary text-white font-semibold hover:bg-primary-dark"
                      >
                        <Plus className="w-3 h-3" /> Chọn
                      </button>
                    </div>
                  ))}
                </div>
              </div>

              {/* Danh sách NV đã chọn */}
              <div className="space-y-3">
                {wishes.length === 0 ? (
                  <div className="py-8 text-center text-sm text-slate-500 border border-dashed border-slate-300 rounded-xl">
                    Bạn chưa chọn nguyện vọng nào. Hãy bấm &ldquo;Chọn&rdquo; từ danh sách ngành hoặc khối gợi ý.
                  </div>
                ) : (
                  wishes.map((w, idx) => {
                    const m = majors.find((x) => x.code === w.major_code);
                    const calc = calcCombinationScore(
                      w.combo_code,
                      subjectAvgs,
                      form.priority_area,
                      form.priority_group,
                      form.conduct_10,
                      form.conduct_11,
                      form.conduct_12
                    );
                    const bench = m?.benchmark ?? 18.0;
                    const label = calc
                      ? getProbabilityLabel(calc.total_score, bench, calc.is_eligible)
                      : "Chưa đủ điều kiện";
                    const badgeCls =
                      label === "Cao"
                        ? "bg-emerald-100 text-emerald-800"
                        : label === "Khá"
                        ? "bg-blue-100 text-blue-800"
                        : label === "Thấp"
                        ? "bg-amber-100 text-amber-800"
                        : "bg-red-100 text-red-700";

                    return (
                      <div
                        key={w.major_code}
                        draggable
                        onDragStart={() => setDragIdx(idx)}
                        onDragOver={(e) => e.preventDefault()}
                        onDrop={() => {
                          if (dragIdx === null || dragIdx === idx) return;
                          dirtyRef.current = true;
                          setWishes((prev) => {
                            const copy = [...prev];
                            const [moved] = copy.splice(dragIdx, 1);
                            copy.splice(idx, 0, moved);
                            return copy;
                          });
                          setDragIdx(null);
                        }}
                        className="p-4 rounded-xl border border-slate-200 bg-slate-50/70 space-y-2 cursor-move"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div className="flex items-center gap-2">
                            <span className="px-2.5 py-0.5 rounded-full bg-primary text-white text-xs font-bold">
                              NV{idx + 1}
                            </span>
                            <span className="font-bold text-slate-900 text-sm">
                              [{w.major_code}] {m?.name || w.major_code}
                            </span>
                          </div>
                          <div className="flex items-center gap-1">
                            <button
                              type="button"
                              onClick={() => moveWish(idx, -1)}
                              className="p-1 rounded hover:bg-slate-200"
                              title="Lên"
                            >
                              <ArrowUp className="w-4 h-4" />
                            </button>
                            <button
                              type="button"
                              onClick={() => moveWish(idx, 1)}
                              className="p-1 rounded hover:bg-slate-200"
                              title="Xuống"
                            >
                              <ArrowDown className="w-4 h-4" />
                            </button>
                            <button
                              type="button"
                              onClick={() => {
                                dirtyRef.current = true;
                                setWishes((prev) => prev.filter((_, i) => i !== idx));
                              }}
                              className="p-1 rounded text-red-600 hover:bg-red-50"
                              title="Xóa"
                            >
                              <Trash2 className="w-4 h-4" />
                            </button>
                          </div>
                        </div>

                        <div className="flex flex-wrap items-center justify-between gap-3 text-xs pt-1">
                          <div className="flex items-center gap-2">
                            <span className="text-slate-600">Tổ hợp xét tuyển:</span>
                            <select
                              value={w.combo_code}
                              onChange={(e) => {
                                dirtyRef.current = true;
                                const val = e.target.value;
                                setWishes((prev) =>
                                  prev.map((item, i) =>
                                    i === idx ? { ...item, combo_code: val } : item
                                  )
                                );
                              }}
                              className="px-2.5 py-1 rounded-lg border border-slate-300 bg-white font-semibold text-primary-dark"
                            >
                              {(m?.combos || [w.combo_code]).map((c: string) => (
                                <option key={c} value={c}>
                                  {c}
                                </option>
                              ))}
                            </select>
                          </div>

                          <div className="flex flex-wrap items-center gap-3">
                            <span>
                              Điểm 3 môn: <strong>{calc ? calc.three_subject_score.toFixed(2) : "—"}</strong>
                            </span>
                            <span>
                              Ưu tiên: <strong>{calc ? calc.priority_score.toFixed(2) : "—"}</strong>
                            </span>
                            <span className="text-sm text-primary-dark">
                              Tổng: <strong>{calc ? calc.total_score.toFixed(2) : "—"}</strong>
                            </span>
                            <span className="text-slate-500">Chuẩn TK: {bench.toFixed(2)}</span>
                            <span className={`px-2 py-0.5 rounded-full font-semibold ${badgeCls}`}>
                              {label}
                            </span>
                          </div>
                        </div>
                      </div>
                    );
                  })
                )}
              </div>
            </div>

            {/* Phải: Gợi ý 5 ngành phù hợp + Điểm các tổ hợp của bạn */}
            <div className="lg:col-span-5 space-y-5">
              <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm">
                <h3 className="font-bold text-primary-dark text-sm mb-3">
                  5 ngành phù hợp với điểm của bạn
                </h3>
                {recommendedMajors.length === 0 ? (
                  <p className="text-xs text-slate-500">
                    Nhập đủ điểm ở Bước 2 để xem gợi ý các ngành bạn có điểm đạt từ điểm chuẩn tham khảo trở lên.
                  </p>
                ) : (
                  <div className="space-y-2">
                    {recommendedMajors.map((m) => (
                      <div
                        key={m.code}
                        className="p-2.5 rounded-xl border border-slate-200 flex items-center justify-between text-xs"
                      >
                        <div>
                          <div className="font-semibold text-slate-900">{m.name}</div>
                          <div className="text-slate-500">
                            Tổ hợp {m.best.combo_code}: <strong>{m.best.total_score.toFixed(2)}</strong> (Chuẩn: {m.benchmark})
                          </div>
                        </div>
                        <button
                          type="button"
                          onClick={() => addWishByMajor(m.code)}
                          className="px-2.5 py-1 rounded bg-primary-light text-primary font-semibold hover:bg-blue-100"
                        >
                          + Thêm
                        </button>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              <div className="bg-white rounded-2xl border border-slate-200 p-5 shadow-sm">
                <h3 className="font-bold text-primary-dark text-sm mb-3">
                  Điểm các tổ hợp của bạn ({allCombos.length})
                </h3>
                <div className="max-h-64 overflow-y-auto divide-y divide-slate-100 text-xs">
                  {allCombos.map((c) => (
                    <div key={c.combo_code} className="py-2 flex justify-between">
                      <span className="font-semibold text-primary">{c.combo_code}</span>
                      <span className="font-bold text-slate-900">{c.total_score.toFixed(2)}</span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>

          <div className="flex justify-between">
            <button
              onClick={() => setStep(2)}
              className="px-4 py-2 rounded-xl border border-slate-300 bg-white text-sm font-medium"
            >
              ← Quay lại Bước 2
            </button>
            <button
              onClick={async () => {
                await saveDraftSilent(4);
                setStep(4);
              }}
              className="bg-primary hover:bg-primary-dark text-white font-semibold px-6 py-2.5 rounded-xl text-sm"
            >
              Tiếp tục Bước 4 →
            </button>
          </div>
        </div>
      )}

      {/* BƯỚC 4: MINH CHỨNG ƯU TIÊN */}
      {step === 4 && (
        <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm space-y-5">
          <h2 className="font-bold text-lg text-primary-dark">
            Bước 4: Minh chứng đối tượng / khu vực ưu tiên (Không bắt buộc)
          </h2>
          <p className="text-sm text-slate-600">
            Nếu bạn thuộc nhóm đối tượng ưu tiên (UT1, UT2) hoặc cần bổ sung giấy tờ xác nhận cư trú/đổi họ tên, vui lòng tải ảnh hoặc tệp PDF tại đây.
          </p>

          <div className="flex flex-wrap gap-3">
            <label className="inline-flex items-center gap-2 bg-primary text-white text-sm font-semibold px-4 py-2.5 rounded-xl cursor-pointer hover:bg-primary-dark">
              <FileUp className="w-4 h-4" />
              <span>Tải minh chứng lên</span>
              <input
                type="file"
                accept="image/jpeg,image/png,image/webp,application/pdf"
                className="hidden"
                onChange={(e) => {
                  const f = e.target.files?.[0];
                  if (f) handleProofUpload(f, "PRIORITY");
                }}
              />
            </label>
          </div>

          {proofs.length > 0 && (
            <div className="space-y-2">
              {proofs.map((p, idx) => (
                <div
                  key={idx}
                  className="p-3 rounded-xl border border-slate-200 flex items-center justify-between text-sm"
                >
                  <span>{p.file_name}</span>
                  <button
                    type="button"
                    onClick={() => {
                      dirtyRef.current = true;
                      setProofs((prev) => prev.filter((_, i) => i !== idx));
                    }}
                    className="text-red-600 text-xs hover:underline"
                  >
                    Xóa
                  </button>
                </div>
              ))}
            </div>
          )}

          <div className="flex justify-between pt-4">
            <button
              onClick={() => setStep(3)}
              className="px-4 py-2 rounded-xl border border-slate-300 text-sm font-medium"
            >
              ← Quay lại Bước 3
            </button>
            <button
              onClick={async () => {
                await saveDraftSilent(5);
                setStep(5);
              }}
              className="bg-primary hover:bg-primary-dark text-white font-semibold px-6 py-2.5 rounded-xl text-sm"
            >
              Tiếp tục Xem lại & Nộp →
            </button>
          </div>
        </div>
      )}

      {/* BƯỚC 5: XEM LẠI & CAM KẾT NỘP HỒ SƠ */}
      {step === 5 && (
        <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm space-y-5">
          <h2 className="font-bold text-lg text-primary-dark">
            Bước 5: Xem lại hồ sơ & Cam kết nộp
          </h2>

          <div className="grid md:grid-cols-2 gap-4 text-sm bg-surface p-4 rounded-xl border border-slate-200">
            <div>
              <strong>Họ và tên:</strong> {form.full_name || "—"}
            </div>
            <div>
              <strong>Số CCCD:</strong> {form.cccd || "—"}
            </div>
            <div>
              <strong>Ngày sinh:</strong> {form.dob || "—"} • <strong>Giới tính:</strong> {form.gender}
            </div>
            <div>
              <strong>Điện thoại:</strong> {form.phone || "—"} • <strong>Email:</strong> {form.email}
            </div>
            <div>
              <strong>Trường THPT lớp 12:</strong> {form.high_school_12_name || "—"}
            </div>
            <div>
              <strong>Ưu tiên:</strong> {form.priority_area} / {form.priority_group}
            </div>
          </div>

          <div>
            <h3 className="font-bold text-sm text-slate-800 mb-2">
              Danh sách nguyện vọng đăng ký ({wishes.length}):
            </h3>
            <div className="space-y-2">
              {wishes.map((w, i) => {
                const m = majors.find((x) => x.code === w.major_code);
                const calc = calcCombinationScore(
                  w.combo_code,
                  subjectAvgs,
                  form.priority_area,
                  form.priority_group,
                  form.conduct_10,
                  form.conduct_11,
                  form.conduct_12
                );
                return (
                  <div
                    key={w.major_code}
                    className="p-3 rounded-xl border border-slate-200 flex justify-between text-sm"
                  >
                    <span>
                      <strong>NV{i + 1}:</strong> [{w.major_code}] {m?.name || w.major_code} (Tổ hợp {w.combo_code})
                    </span>
                    <span className="font-bold text-primary-dark">
                      {calc ? `${calc.total_score.toFixed(2)} điểm` : "Chưa đủ điểm môn"}
                    </span>
                  </div>
                );
              })}
            </div>
          </div>

          <label className="flex items-start gap-3 p-4 rounded-xl bg-amber-50 border border-amber-200 cursor-pointer text-sm">
            <input
              type="checkbox"
              checked={declaration}
              onChange={(e) => {
                dirtyRef.current = true;
                setDeclaration(e.target.checked);
              }}
              className="mt-1 w-4 h-4"
            />
            <span>
              Tôi xin cam đoan mọi thông tin, điểm học bạ và ảnh chụp tải lên là hoàn toàn đúng sự thật. Nếu sai tôi xin hoàn toàn chịu trách nhiệm theo Quy chế tuyển sinh. Tôi đã hiểu phải đăng ký nguyện vọng chính thức trên Cổng tuyển sinh Bộ GD&ĐT với mã trường <strong>MDA</strong>.
            </span>
          </label>

          <div className="p-3 rounded-xl border border-slate-200 bg-slate-50 flex items-center gap-2 text-xs text-slate-600">
            <CheckCircle2 className="w-4 h-4 text-emerald-600" />
            <span>Đã xác minh bảo mật chống tự động (Cloudflare Turnstile)</span>
          </div>

          <div className="flex justify-between pt-2">
            <button
              onClick={() => setStep(4)}
              className="px-4 py-2.5 rounded-xl border border-slate-300 text-sm font-medium"
            >
              ← Quay lại Bước 4
            </button>
            <button
              disabled={!declaration || submitting}
              onClick={handleSubmitApplication}
              className="bg-accent hover:bg-accent-dark disabled:opacity-50 text-white font-bold px-8 py-3 rounded-xl shadow transition"
            >
              {submitting ? "Đang nộp hồ sơ..." : "Xác nhận & Nộp hồ sơ chính thức"}
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
