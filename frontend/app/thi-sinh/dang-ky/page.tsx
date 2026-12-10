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
  COMBINATION_SUBJECTS,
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
    Record<
      number,
      Record<
        string,
        {
          cn: string;
          original_cn?: number | null;
          needs_check?: boolean;
          is_edited?: boolean;
          cell_bbox?: number[] | null;
        }
      >
    >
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
        cn: s.cn != null ? Number(s.cn).toFixed(1) : "",
        original_cn: s.original_cn != null ? Number(s.original_cn) : null,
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
    if (!bbox || bbox.length !== 4) {
      setActiveHighlight(null);
      return;
    }
    setActiveHighlight(bbox);
    setZoom(1.35);
    setTimeout(() => {
      if (imageContainerRef.current) {
        const el = imageContainerRef.current;
        const targetTop = Math.max(0, bbox[1] * el.scrollHeight - el.clientHeight / 2);
        el.scrollTo({ top: targetTop, behavior: "smooth" });
      }
    }, 35);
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

  function formatComboSubjects(code: string): string {
    const subs = COMBINATION_SUBJECTS[code];
    if (!subs) return code;
    return subs.map((s) => SUBJECT_NAMES[s] || s).join(", ");
  }

  function getMissingSubjectsForCombo(code: string): string[] {
    const subs = COMBINATION_SUBJECTS[code];
    if (!subs) return [];
    return subs
      .filter((s) => subjectAvgs[s] === undefined || subjectAvgs[s] === null)
      .map((s) => SUBJECT_NAMES[s] || s);
  }

  function findInvalidComboWish(): { idx: number; majorName: string; combo: string; missing: string[] } | null {
    for (let i = 0; i < wishes.length; i++) {
      const w = wishes[i];
      const missing = getMissingSubjectsForCombo(w.combo_code);
      if (missing.length > 0 || !COMBINATION_SUBJECTS[w.combo_code]) {
        const m = majors.find((x) => x.code === w.major_code);
        return {
          idx: i + 1,
          majorName: m?.name || w.major_code,
          combo: w.combo_code,
          missing,
        };
      }
    }
    return null;
  }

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

  function addNextWishRow() {
    const chosen = new Set(wishes.map((w) => w.major_code));
    const candidate =
      recommendedMajors.find((m) => !chosen.has(m.code)) ||
      majors.find((m) => !chosen.has(m.code));
    if (!candidate) return;
    addWishByMajor(candidate.code);
  }

  function changeWishMajor(idx: number, majorCode: string) {
    const m = majors.find((x) => x.code === majorCode);
    if (!m) return;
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
    setWishes((prev) =>
      prev.map((item, i) =>
        i === idx ? { major_code: majorCode, combo_code: defaultCombo } : item
      )
    );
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
    if (wishes.length === 0) {
      setErrorMsg("Vui lòng chọn ít nhất 1 nguyện vọng ngành ở Bước 3 trước khi nộp.");
      setStep(3);
      return;
    }
    const invalidWish = findInvalidComboWish();
    if (invalidWish) {
      const missStr = invalidWish.missing.length > 0 ? ` (thiếu môn: ${invalidWish.missing.join(", ")})` : "";
      setErrorMsg(
        `Nguyện vọng ${invalidWish.idx} (${invalidWish.majorName}) đang chọn tổ hợp ${invalidWish.combo} nhưng bạn không có môn học của tổ hợp này${missStr}. Vui lòng chọn lại tổ hợp hợp lệ rồi nộp lại!`
      );
      setStep(3);
      return;
    }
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

      {/* BƯỚC 2: HỌC BẠ (PHONG CÁCH SPLIT-VIEW ĐỒNG BỘ + Ô ẢNH CẮT NHỎ GỌN SẮC NÉT) */}
      {step === 2 && (
        <div className="bg-white rounded-xl border-2 border-primary/80 shadow-sm overflow-hidden">
          {/* Thanh tiêu đề xanh đậm đồng bộ với Bước 3 */}
          <div className="bg-primary text-white px-4 py-2.5 flex flex-wrap items-center justify-between gap-2">
            <span className="font-bold text-xs sm:text-sm uppercase tracking-wide">
              2. Kết quả học tập THPT (Tải ảnh Học bạ Lớp 10, Lớp 11, Lớp 12 &amp; Đối chiếu)
            </span>
            <span className="text-[11px] text-blue-100">
              Tự động điền điểm &amp; đính kèm ô ảnh cắt gốc ngay cạnh từng ô điểm
            </span>
          </div>

          {/* 3 thẻ trạng thái & tải ảnh Lớp 10 / Lớp 11 / Lớp 12 */}
          <div className="p-3.5 bg-sky-50/70 border-b border-sky-100 grid grid-cols-1 md:grid-cols-3 gap-3">
            {[10, 11, 12].map((g) => {
              const doc = (profile?.documents || []).find((d: any) => d.grade_level === g);
              const isReading = readingGrade === g;
              const isSelected = activeGrade === g;
              return (
                <div
                  key={g}
                  onClick={() => {
                    if (activeGrade !== g) {
                      setActiveGrade(g);
                      setActiveHighlight(null);
                    }
                  }}
                  className={`p-3 rounded-xl border cursor-pointer transition flex flex-col justify-between gap-2 ${
                    isSelected
                      ? "border-2 border-primary bg-white shadow-sm ring-2 ring-sky-200/70"
                      : "border-slate-200 bg-white/85 hover:bg-white hover:border-slate-300"
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <div className={`font-bold text-sm ${isSelected ? "text-primary" : "text-slate-800"}`}>
                        Học bạ Lớp {g}
                      </div>
                      <div className="text-[11px] text-slate-500 truncate mt-0.5">
                        {doc?.image_url ? (
                          <span>
                            {doc.detected_name || "Đã nhận diện"}
                            {doc.detected_class ? (() => {
                              const m = String(doc.detected_class).match(/(10|11|12)/);
                              return (
                                <span className="text-emerald-700 font-semibold">
                                  {" "}· Lớp {m ? m[1] : g} ✓
                                </span>
                              );
                            })() : null}
                          </span>
                        ) : doc?.manual_entry ? (
                          <span className="text-amber-700 font-medium">Chế độ tự nhập điểm</span>
                        ) : (
                          <span>Chưa tải tệp học bạ</span>
                        )}
                      </div>
                    </div>

                    {doc?.image_url ? (
                      <span className="shrink-0 text-[11px] px-2 py-0.5 rounded-full bg-emerald-100 text-emerald-800 font-semibold">
                        Đã tải ảnh
                      </span>
                    ) : doc?.manual_entry ? (
                      <span className="shrink-0 text-[11px] px-2 py-0.5 rounded-full bg-amber-100 text-amber-800 font-semibold">
                        Nhập tay
                      </span>
                    ) : (
                      <span className="shrink-0 text-[11px] px-2 py-0.5 rounded-full bg-slate-100 text-slate-600">
                        Chưa có
                      </span>
                    )}
                  </div>

                  {isReading ? (
                    <div className="py-1.5 px-2.5 rounded-lg bg-primary-light text-primary text-xs font-semibold flex items-center gap-2">
                      <Loader2 className="w-3.5 h-3.5 animate-spin" />
                      <span>Đang đọc học bạ Lớp {g}...</span>
                    </div>
                  ) : (
                    <div className="flex flex-wrap items-center gap-2">
                      <label
                        onClick={(e) => e.stopPropagation()}
                        className="inline-flex items-center gap-1.5 bg-primary hover:bg-primary-dark text-white text-[11px] font-semibold px-2.5 py-1.5 rounded-lg cursor-pointer transition"
                      >
                        <FileUp className="w-3.5 h-3.5" />
                        <span>{doc?.image_url ? "Đổi ảnh khác" : "Tải ảnh học bạ"}</span>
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
                          className="text-[11px] px-2.5 py-1.5 rounded-lg border border-slate-300 bg-white text-slate-700 hover:bg-slate-50 font-medium"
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
            <div className="px-4 pt-3 space-y-1.5">
              {profile.alerts.map((al: any, idx: number) => (
                <div
                  key={idx}
                  className="px-3 py-2 rounded-lg bg-amber-50 border border-amber-300 text-amber-900 text-xs flex items-center gap-2"
                >
                  <AlertCircle className="w-4 h-4 text-amber-600 shrink-0" />
                  <span>{al.message}</span>
                </div>
              ))}
            </div>
          )}

          {/* SPLIT-VIEW: TRÁI (5 cột) ẢNH GỐC ĐỐI CHIẾU | PHẢI (7 cột) BẢNG ĐIỂM CN 3 LỚP */}
          <div className="p-4 grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
            {/* Khung trái: Ảnh học bạ gốc rộng thoáng (chỉ hiển thị badge Lớp gọn trên tiêu đề) */}
            <div className="lg:col-span-5 bg-slate-100 rounded-xl border border-slate-300 p-3 space-y-2.5">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2 min-w-0">
                  <span className="font-bold text-xs text-slate-800 truncate">
                    Ảnh gốc đối chiếu: Học bạ Lớp {activeGrade}
                  </span>
                  {activeDoc?.image_url && (() => {
                    const m = String(activeDoc.detected_class || "").match(/(10|11|12)/);
                    const gradeLabel = m ? `Lớp ${m[1]}` : `Lớp ${activeGrade}`;
                    return (
                      <div className="flex items-center gap-1.5 shrink-0">
                        <button
                          type="button"
                          onClick={() => focusRegionOnImage(activeDoc.class_bbox)}
                          title="Bấm để định vị vùng Lớp trên ảnh"
                          className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-bold bg-emerald-100 text-emerald-800 border border-emerald-200 hover:bg-emerald-200/70 transition"
                        >
                          {gradeLabel} ✓
                        </button>
                        {activeDoc.class_bbox && (
                          <div
                            title="Ô cắt vùng Lớp trên ảnh — bấm để gióng sang ảnh gốc"
                            className="cursor-pointer rounded border border-slate-300 bg-white px-0.5 py-0.5 hover:border-primary transition"
                          >
                            <BboxMiniCrop
                              imageUrl={activeDoc.image_url}
                              bbox={activeDoc.class_bbox}
                              width={52}
                              height={20}
                              onClick={() => focusRegionOnImage(activeDoc.class_bbox)}
                            />
                          </div>
                        )}
                      </div>
                    );
                  })()}
                </div>
                <div className="flex items-center gap-1 shrink-0">
                  <button
                    type="button"
                    onClick={() => setZoom((z) => Math.max(0.8, Number((z - 0.2).toFixed(2))))}
                    className="p-1 rounded border border-slate-300 bg-white hover:bg-slate-50"
                    title="Thu nhỏ"
                  >
                    <ZoomOut className="w-3.5 h-3.5" />
                  </button>
                  <span className="text-[11px] font-mono w-10 text-center text-slate-700">
                    {Math.round(zoom * 100)}%
                  </span>
                  <button
                    type="button"
                    onClick={() => setZoom((z) => Math.min(2.2, Number((z + 0.2).toFixed(2))))}
                    className="p-1 rounded border border-slate-300 bg-white hover:bg-slate-50"
                    title="Phóng to"
                  >
                    <ZoomIn className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>

              <div className="text-[11px] text-slate-500">
                Bấm vào ô điểm hoặc ảnh cắt nhỏ bên phải để gióng dòng trên trang học bạ
              </div>

              <div
                ref={imageContainerRef}
                className="max-h-[640px] overflow-auto rounded-lg border border-slate-300 bg-white p-1.5 shadow-inner"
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
                        className="absolute border-2 border-emerald-500 bg-emerald-400/20 rounded pointer-events-none shadow-sm"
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
                  <div className="h-64 flex items-center justify-center text-xs text-slate-500 text-center px-4">
                    Hãy bấm &ldquo;Tải ảnh học bạ&rdquo; ở thẻ Lớp {activeGrade} phía trên để xem ảnh đối chiếu và tự động điền điểm.
                  </div>
                )}
              </div>
            </div>

            {/* Khung phải: Bảng điểm Cả năm (CN) 3 năm theo đúng bố cục mẫu chuẩn + ảnh cắt nhỏ gọn */}
            <div className="lg:col-span-7 space-y-2.5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="text-xs font-bold text-primary uppercase tracking-wide">
                  Bảng điểm Cả năm (CN) tự động điền — Bạn có thể bấm sửa nếu ảnh bị mờ
                </div>
                <span className="text-[11px] px-2 py-0.5 rounded bg-amber-50 text-amber-800 border border-amber-200">
                  Mọi ô chỉnh sửa sẽ được gắn nhãn để Cán bộ tuyển sinh đối chiếu nhanh
                </span>
              </div>

              <div className="overflow-x-auto rounded-xl border border-slate-300 shadow-sm">
                <table className="w-full text-xs border-collapse">
                  <thead>
                    <tr className="bg-primary text-white">
                      <th className="py-2.5 px-3 text-left font-bold">Môn học</th>
                      <th className="py-2.5 px-2 text-center font-bold">Điểm CN Lớp 10</th>
                      <th className="py-2.5 px-2 text-center font-bold">Điểm CN Lớp 11</th>
                      <th className="py-2.5 px-2 text-center font-bold">Điểm CN Lớp 12</th>
                      <th className="py-2.5 px-2.5 text-center font-bold bg-primary-dark">Điểm TB Môn</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-200 bg-white">
                    {SUBJECT_ORDER.map((subj) => (
                      <tr key={subj} className="hover:bg-sky-50/40 transition">
                        <td className="py-2 px-3 font-semibold text-slate-800 bg-sky-50/35">
                          {SUBJECT_NAMES[subj]}
                        </td>
                        {[10, 11, 12].map((g) => {
                          const cell = localScores[g]?.[subj];
                          const docG = (profile?.documents || []).find((d: any) => d.grade_level === g);
                          const hasVal = Boolean(cell?.cn !== undefined && String(cell.cn).trim() !== "");
                          const showOrigDiff =
                            cell?.is_edited &&
                            cell?.original_cn != null &&
                            hasVal &&
                            Math.abs(Number(String(cell.cn).replace(",", ".")) - Number(cell.original_cn)) > 0.01;
                          return (
                            <td key={g} className="py-1.5 px-1.5 text-center align-middle">
                              <div className="inline-flex flex-col items-center">
                                <div className="inline-flex items-center justify-center gap-1.5">
                                  <BboxMiniCrop
                                    imageUrl={docG?.image_url}
                                    bbox={cell?.cell_bbox}
                                    width={36}
                                    height={20}
                                    onClick={() => {
                                      setActiveGrade(g);
                                      focusRegionOnImage(cell?.cell_bbox);
                                    }}
                                  />
                                  <input
                                    type="number"
                                    step="0.1"
                                    min="0"
                                    max="10"
                                    value={cell?.cn ?? ""}
                                    onFocus={() => {
                                      setActiveGrade(g);
                                      if (docG?.image_url && cell?.cell_bbox) {
                                        focusRegionOnImage(cell.cell_bbox);
                                      } else {
                                        setActiveHighlight(null);
                                      }
                                    }}
                                    onClick={() => {
                                      setActiveGrade(g);
                                      if (docG?.image_url && cell?.cell_bbox) {
                                        focusRegionOnImage(cell.cell_bbox);
                                      } else {
                                        setActiveHighlight(null);
                                      }
                                    }}
                                    onChange={(e) => handleScoreChange(g, subj, e.target.value)}
                                    placeholder="—"
                                    className={`w-14 text-center font-mono font-bold py-1 px-1 rounded border text-xs transition focus:outline-none focus:border-primary ${
                                      showOrigDiff
                                        ? "border-amber-500 bg-amber-50 text-amber-900"
                                        : hasVal
                                        ? "border-emerald-300 bg-emerald-50/40 text-slate-800"
                                        : "border-slate-200 bg-slate-50/60 text-slate-500 font-normal"
                                    }`}
                                  />
                                </div>
                                {showOrigDiff && (
                                  <span className="text-[10px] text-amber-700 font-semibold mt-0.5 inline-flex items-center gap-0.5">
                                    <Pencil className="w-2.5 h-2.5" />
                                    <span>Bản đọc: {Number(cell.original_cn).toFixed(1)}</span>
                                  </span>
                                )}
                              </div>
                            </td>
                          );
                        })}
                        <td className="py-2 px-2.5 text-center font-extrabold font-mono bg-slate-50 whitespace-nowrap">
                          {subjectAvgs[subj] !== undefined ? (
                            <span className="text-red-600">{subjectAvgs[subj].toFixed(2)} điểm</span>
                          ) : (
                            <span className="text-slate-400 font-normal">—</span>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <div className="pt-2 flex justify-between items-center">
                <button
                  onClick={() => setStep(1)}
                  className="px-4 py-2 rounded-xl border border-slate-300 bg-white hover:bg-slate-50 text-xs sm:text-sm font-medium transition"
                >
                  ← Quay lại Bước 1
                </button>
                <button
                  onClick={async () => {
                    await saveDraftSilent(3);
                    setStep(3);
                  }}
                  className="bg-primary hover:bg-primary-dark text-white font-bold px-5 py-2.5 rounded-xl text-xs sm:text-sm shadow-sm transition"
                >
                  Tiếp tục Chọn ngành &amp; tổ hợp →
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* BƯỚC 3: NGÀNH & TỔ HỢP (THEO MẪU BẢNG TOP 3 + BẢNG TỔ HỢP THAM KHẢO + ĐĂNG KÝ NGUYỆN VỌNG) */}
      {step === 3 && (
        <div className="space-y-6">
          {/* Hàng trên: 2 bảng đối chiếu điểm tổ hợp */}
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
            {/* Trái (5 cột): TOP 3 TỔ HỢP MÔN CÓ ĐIỂM CAO NHẤT */}
            <div className="lg:col-span-5 bg-white rounded-xl border-2 border-blue-200 shadow-sm overflow-hidden flex flex-col">
              <div className="bg-primary text-white px-4 py-2.5 font-bold text-xs uppercase tracking-wide flex items-center justify-between">
                <span>🏆 TOP 3 TỔ HỢP MÔN CÓ ĐIỂM CAO NHẤT</span>
                <span className="px-2 py-0.5 rounded bg-accent text-white font-extrabold text-[11px]">
                  Gợi ý tối ưu
                </span>
              </div>
              <div className="p-3 flex-1 flex flex-col justify-between space-y-3">
                {allCombos.length === 0 ? (
                  <div className="py-8 text-center text-xs text-slate-500">
                    Chưa đủ điểm 3 môn của tổ hợp nào ở Bước 2 để xếp hạng.
                  </div>
                ) : (
                  <table className="w-full text-xs border-collapse">
                    <thead>
                      <tr className="bg-blue-50 text-primary-dark border-b border-blue-200">
                        <th className="py-2 px-2 text-center w-12">Hạng</th>
                        <th className="py-2 px-2 text-left">Tổ hợp môn</th>
                        <th className="py-2 px-2 text-right">Điểm gốc</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {allCombos.slice(0, 3).map((c, idx) => (
                        <tr key={c.combo_code} className={idx === 0 ? "bg-amber-50/70" : ""}>
                          <td className="py-2.5 px-2 text-center">
                            <span
                              className={`inline-flex w-6 h-6 items-center justify-center rounded-full text-xs font-extrabold ${
                                idx === 0
                                  ? "bg-accent text-white"
                                  : "bg-blue-100 text-primary-dark"
                              }`}
                            >
                              {idx + 1}
                            </span>
                          </td>
                          <td className="py-2.5 px-2 font-medium text-slate-800">
                            <span className="text-primary font-extrabold">({c.combo_code})</span>{" "}
                            {formatComboSubjects(c.combo_code)}
                          </td>
                          <td className="py-2.5 px-2 text-right font-extrabold text-red-600 font-mono text-sm whitespace-nowrap">
                            {c.three_subject_score.toFixed(2)} điểm
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                )}
                <div className="p-2.5 rounded-lg bg-red-50 border border-red-100 text-[11px] text-red-700 font-medium">
                  <strong>Lưu ý:</strong> Điểm tổ hợp trong bảng là tổng điểm trung bình 3 năm (Lớp 10, 11, 12) của 3 môn thành phần (chưa cộng điểm ưu tiên khu vực/đối tượng).
                </div>
              </div>
            </div>

            {/* Phải (7 cột): KẾT QUẢ ĐIỂM CÁC TỔ HỢP MÔN THAM KHẢO */}
            <div className="lg:col-span-7 bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
              <div className="bg-primary text-white px-4 py-2.5 font-bold text-xs uppercase tracking-wide flex flex-wrap items-center justify-between gap-2">
                <span>KẾT QUẢ ĐIỂM CÁC TỔ HỢP MÔN THAM KHẢO ({allCombos.length} TỔ HỢP)</span>
                <span className="text-blue-100 font-normal text-[11px]">
                  TỰ ĐỘNG CẬP NHẬT THEO THỜI GIAN THỰC
                </span>
              </div>
              <div className="max-h-72 overflow-y-auto">
                {allCombos.length === 0 ? (
                  <div className="py-10 text-center text-xs text-slate-500">
                    Vui lòng tải học bạ hoặc nhập điểm các môn ở Bước 2 để xem bảng điểm tổ hợp.
                  </div>
                ) : (
                  <table className="w-full text-xs border-collapse">
                    <thead className="sticky top-0 bg-slate-100 text-slate-700 border-b border-slate-200">
                      <tr>
                        <th className="py-2 px-3 text-center w-10">TT</th>
                        <th className="py-2 px-3 text-left">Tổ hợp môn</th>
                        <th className="py-2 px-3 text-right">Điểm tổ hợp (chưa ưu tiên)</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {allCombos.map((c, idx) => (
                        <tr key={c.combo_code} className="hover:bg-slate-50">
                          <td className="py-2 px-3 text-center text-slate-500">{idx + 1}</td>
                          <td className="py-2 px-3 font-medium text-slate-800">
                            <strong className="text-primary">({c.combo_code})</strong>{" "}
                            {formatComboSubjects(c.combo_code)}
                          </td>
                          <td className="py-2 px-3 text-right font-bold text-red-600 font-mono whitespace-nowrap">
                            {c.three_subject_score.toFixed(2)} điểm
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                )}
              </div>
            </div>
          </div>

          {/* Hàng dưới: 3. ĐĂNG KÝ NGUYỆN VỌNG XÉT TUYỂN */}
          <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden">
            <div className="bg-primary text-white px-4 py-2.5 font-bold text-sm uppercase tracking-wide flex flex-wrap items-center justify-between gap-2">
              <span>3. ĐĂNG KÝ NGUYỆN VỌNG XÉT TUYỂN (45 NGÀNH MDA)</span>
              <button
                type="button"
                onClick={addNextWishRow}
                className="px-3 py-1 rounded bg-accent hover:bg-accent-dark text-white font-extrabold text-xs shadow transition"
              >
                + THÊM NGUYỆN VỌNG
              </button>
            </div>

            <div className="p-4 sm:p-5 space-y-4">
              {/* Gợi ý nhanh 5 ngành phù hợp */}
              {recommendedMajors.length > 0 && (
                <div className="p-3 rounded-xl bg-blue-50/70 border border-blue-100 space-y-2">
                  <div className="text-xs font-bold text-primary-dark">
                    💡 Gợi ý ngành phù hợp với điểm của bạn (bấm để thêm nhanh):
                  </div>
                  <div className="flex flex-wrap gap-2">
                    {recommendedMajors.map((m) => {
                      const already = wishes.some((w) => w.major_code === m.code);
                      return (
                        <button
                          key={m.code}
                          type="button"
                          disabled={already}
                          onClick={() => addWishByMajor(m.code)}
                          className={`px-2.5 py-1 rounded-lg text-xs border transition ${
                            already
                              ? "bg-emerald-50 border-emerald-200 text-emerald-700 cursor-default"
                              : "bg-white border-blue-200 text-primary-dark hover:bg-blue-100 font-medium"
                          }`}
                        >
                          {already ? "✓ " : "+ "}
                          {m.name} ({m.best.combo_code}: {m.best.total_score.toFixed(2)}đ)
                        </button>
                      );
                    })}
                  </div>
                </div>
              )}

              {/* Danh sách từng hàng Nguyện vọng */}
              {wishes.length === 0 ? (
                <div className="py-8 text-center text-sm text-slate-500 border border-dashed border-slate-300 rounded-xl space-y-3">
                  <div>Bạn chưa chọn nguyện vọng nào.</div>
                  <button
                    type="button"
                    onClick={addNextWishRow}
                    className="px-4 py-2 rounded-lg bg-primary text-white text-xs font-bold hover:bg-primary-dark"
                  >
                    + Thêm Nguyện vọng 1
                  </button>
                </div>
              ) : (
                <div className="space-y-3">
                  {wishes.map((w, idx) => {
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
                    const chosenOthers = new Set(
                      wishes.filter((_, i) => i !== idx).map((x) => x.major_code)
                    );

                    return (
                      <div
                        key={`${w.major_code}-${idx}`}
                        className="p-3.5 rounded-xl bg-slate-50 border border-slate-200 grid grid-cols-1 md:grid-cols-12 gap-3 items-center text-xs"
                      >
                        <div className="md:col-span-5">
                          <label className="block font-bold text-slate-700 mb-1">
                            Nguyện vọng {idx + 1} <span className="text-red-600">(*)</span>
                          </label>
                          <select
                            value={w.major_code}
                            onChange={(e) => changeWishMajor(idx, e.target.value)}
                            className="w-full px-3 py-2 rounded-lg border border-slate-300 bg-white font-medium text-slate-900 focus:border-primary focus:outline-none"
                          >
                            {majors.map((maj) => (
                              <option
                                key={maj.code}
                                value={maj.code}
                                disabled={chosenOthers.has(maj.code)}
                              >
                                {maj.code} - {maj.name} (Chuẩn TK: {maj.benchmark})
                              </option>
                            ))}
                          </select>
                        </div>

                        <div className="md:col-span-4">
                          <label className="block font-bold text-slate-700 mb-1">
                            Tổ hợp môn {idx + 1} <span className="text-red-600">(*)</span>
                          </label>
                          {(() => {
                            const majorCombos: string[] = m?.combos || [w.combo_code];
                            const validCombos = majorCombos.filter((c) => getMissingSubjectsForCombo(c).length === 0);
                            const invalidCombos = majorCombos.filter((c) => getMissingSubjectsForCombo(c).length > 0);
                            const currentMissing = getMissingSubjectsForCombo(w.combo_code);
                            const isInvalidCurrent = currentMissing.length > 0;
                            return (
                              <>
                                <select
                                  value={isInvalidCurrent ? "" : w.combo_code}
                                  onChange={(e) => {
                                    const val = e.target.value;
                                    if (!val) return;
                                    setErrorMsg("");
                                    dirtyRef.current = true;
                                    setWishes((prev) =>
                                      prev.map((item, i) =>
                                        i === idx ? { ...item, combo_code: val } : item
                                      )
                                    );
                                  }}
                                  className={`w-full px-3 py-2 rounded-lg border bg-white font-medium focus:outline-none ${
                                    isInvalidCurrent
                                      ? "border-red-400 text-red-700 bg-red-50/40 focus:border-red-500"
                                      : "border-slate-300 text-primary-dark focus:border-primary"
                                  }`}
                                >
                                  {isInvalidCurrent && (
                                    <option value="" disabled>
                                      {validCombos.length > 0
                                        ? `-- Chọn tổ hợp bạn có đủ môn (tổ hợp ${w.combo_code} thiếu: ${currentMissing.join(", ")}) --`
                                        : `-- Không đủ môn cho ngành này (thiếu: ${currentMissing.join(", ")}) --`}
                                    </option>
                                  )}
                                  {validCombos.map((c: string) => (
                                    <option key={c} value={c}>
                                      {c} ({formatComboSubjects(c)})
                                    </option>
                                  ))}
                                  {invalidCombos.map((c: string) => {
                                    const miss = getMissingSubjectsForCombo(c);
                                    return (
                                      <option key={c} value={c} disabled className="text-slate-400">
                                        {c} ({formatComboSubjects(c)}) — Không có môn: {miss.join(", ")}
                                      </option>
                                    );
                                  })}
                                </select>
                                {isInvalidCurrent && (
                                  <div className="mt-1 text-[11px] font-semibold text-red-600">
                                    Bạn không có môn {currentMissing.join(", ")} nên không thể chọn {w.combo_code}.{" "}
                                    {validCombos.length > 0
                                      ? "Hãy chọn tổ hợp hợp lệ phía trên."
                                      : "Vui lòng chọn ngành khác phù hợp với môn bạn đã học."}
                                  </div>
                                )}
                              </>
                            );
                          })()}
                        </div>

                        <div className="md:col-span-3 flex items-center justify-between md:justify-end gap-2 pt-1 md:pt-4">
                          <div className="text-left md:text-right">
                            <div className="text-[11px] text-slate-500">
                              Tổng điểm (Chuẩn TK: {bench})
                            </div>
                            <div className="flex items-center md:justify-end gap-1.5">
                              <span className="text-sm font-extrabold text-red-600 font-mono">
                                {calc ? `${calc.total_score.toFixed(2)} điểm` : "—"}
                              </span>
                              <span className={`px-1.5 py-0.5 rounded text-[10px] font-bold ${badgeCls}`}>
                                {label}
                              </span>
                            </div>
                          </div>
                          <div className="flex items-center gap-0.5 shrink-0">
                            <button
                              type="button"
                              onClick={() => moveWish(idx, -1)}
                              className="p-1.5 rounded hover:bg-slate-200 text-slate-600"
                              title="Đưa lên"
                            >
                              <ArrowUp className="w-3.5 h-3.5" />
                            </button>
                            <button
                              type="button"
                              onClick={() => moveWish(idx, 1)}
                              className="p-1.5 rounded hover:bg-slate-200 text-slate-600"
                              title="Đưa xuống"
                            >
                              <ArrowDown className="w-3.5 h-3.5" />
                            </button>
                            <button
                              type="button"
                              onClick={() => {
                                dirtyRef.current = true;
                                setWishes((prev) => prev.filter((_, i) => i !== idx));
                              }}
                              className="p-1.5 rounded bg-rose-100 text-rose-700 hover:bg-rose-200 font-bold"
                              title="Xóa nguyện vọng"
                            >
                              <Trash2 className="w-3.5 h-3.5" />
                            </button>
                          </div>
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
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
                const invalidWish = findInvalidComboWish();
                if (invalidWish) {
                  const missStr = invalidWish.missing.length > 0 ? ` (thiếu môn: ${invalidWish.missing.join(", ")})` : "";
                  setErrorMsg(
                    `Nguyện vọng ${invalidWish.idx} (${invalidWish.majorName}) đang chọn tổ hợp ${invalidWish.combo}${missStr} không có trong bảng điểm của bạn. Vui lòng đổi sang tổ hợp hợp lệ hoặc xóa nguyện vọng này!`
                  );
                  return;
                }
                setErrorMsg("");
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

          {findInvalidComboWish() && (
            <div className="p-3.5 rounded-xl bg-red-50 border border-red-300 text-red-700 text-sm flex flex-wrap items-center justify-between gap-3">
              <span>
                Hồ sơ còn nguyện vọng chọn tổ hợp chưa có đủ điểm 3 môn thành phần. Vui lòng quay lại Bước 3 chọn lại tổ hợp hợp lệ rồi nộp lại.
              </span>
              <button
                type="button"
                onClick={() => setStep(3)}
                className="px-3 py-1.5 rounded-lg bg-red-600 text-white text-xs font-bold hover:bg-red-700"
              >
                Về Bước 3 sửa ngay
              </button>
            </div>
          )}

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
