"use client";

import React, { useEffect, useMemo, useState } from "react";
import { apiFetch } from "@/lib/api";
import {
  calcAllCombinations,
  calcSubjectAverages,
  getProbabilityLabel,
  pickBestComboForMajor,
  SUBJECT_NAMES,
  SUBJECT_ORDER,
} from "@/lib/scoring";

export default function TinhDiemPage() {
  const [majors, setMajors] = useState<any[]>([]);
  const [area, setArea] = useState("KV3");
  const [group, setGroup] = useState("NONE");
  const [conduct10, setConduct10] = useState("Tốt");
  const [conduct11, setConduct11] = useState("Tốt");
  const [conduct12, setConduct12] = useState("Tốt");

  const [scores, setScores] = useState<Record<number, Record<string, string>>>({
    10: { TOAN: "8.0", VAN: "7.5", ANH: "8.0", LY: "8.2", HOA: "7.8" },
    11: { TOAN: "8.2", VAN: "7.6", ANH: "8.1", LY: "8.4", HOA: "8.0" },
    12: { TOAN: "8.5", VAN: "7.8", ANH: "8.4", LY: "8.6", HOA: "8.2" },
  });

  useEffect(() => {
    apiFetch("/public/majors")
      .then((res) => setMajors(res.items || []))
      .catch(() => setMajors([]));
  }, []);

  const numericScores = useMemo(() => {
    const out: Record<number, Record<string, number | null>> = { 10: {}, 11: {}, 12: {} };
    for (const g of [10, 11, 12]) {
      for (const s of SUBJECT_ORDER) {
        const raw = scores[g]?.[s]?.trim().replace(",", ".");
        if (!raw) {
          out[g][s] = null;
        } else {
          const num = Number(raw);
          out[g][s] = !Number.isNaN(num) && num >= 0 && num <= 10 ? num : null;
        }
      }
    }
    return out;
  }, [scores]);

  const subjectAvgs = useMemo(() => calcSubjectAverages(numericScores), [numericScores]);

  const combinations = useMemo(
    () =>
      calcAllCombinations(
        subjectAvgs,
        area,
        group,
        conduct10,
        conduct11,
        conduct12,
        undefined,
        true
      ),
    [subjectAvgs, area, group, conduct10, conduct11, conduct12]
  );

  const matchingMajors = useMemo(() => {
    const list: any[] = [];
    for (const m of majors) {
      const best = pickBestComboForMajor(
        m.combos || [],
        subjectAvgs,
        area,
        group,
        conduct10,
        conduct11,
        conduct12
      );
      if (!best) continue;
      const diff = Number((best.total_score - m.benchmark).toFixed(2));
      const label = getProbabilityLabel(best.total_score, m.benchmark, best.is_eligible);
      list.push({ ...m, best, diff, label });
    }
    list.sort((a, b) => Number(b.best.is_eligible) - Number(a.best.is_eligible) || b.diff - a.diff);
    return list;
  }, [majors, subjectAvgs, area, group, conduct10, conduct11, conduct12]);

  function setCell(grade: number, subj: string, value: string) {
    setScores((prev) => ({
      ...prev,
      [grade]: { ...(prev[grade] || {}), [subj]: value },
    }));
  }

  return (
    <div className="max-w-7xl mx-auto px-4 py-8 space-y-6">
      <div className="bg-white rounded-2xl border border-slate-200 p-6 shadow-sm">
        <h1 className="text-xl md:text-2xl font-bold text-primary-dark">
          Công cụ tính điểm xét tuyển học bạ (Không cần đăng nhập)
        </h1>
        <p className="text-sm text-slate-600 mt-1">
          Nhập điểm trung bình cả năm lớp 10, 11, 12 của các môn bạn học để hệ thống tự tính điểm các tổ hợp và so sánh với điểm chuẩn tham khảo 45 ngành.
        </p>

        {/* Khu vực, đối tượng, hạnh kiểm */}
        <div className="grid grid-cols-2 md:grid-cols-5 gap-3 mt-5 bg-surface p-4 rounded-xl border border-slate-200">
          <div>
            <label className="block text-xs font-semibold text-slate-600 mb-1">Khu vực ưu tiên</label>
            <select
              value={area}
              onChange={(e) => setArea(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
            >
              <option value="KV1">KV1 (+0,75)</option>
              <option value="KV2-NT">KV2-NT (+0,50)</option>
              <option value="KV2">KV2 (+0,25)</option>
              <option value="KV3">KV3 (0,00)</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-600 mb-1">Đối tượng ưu tiên</label>
            <select
              value={group}
              onChange={(e) => setGroup(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
            >
              <option value="NONE">Không ưu tiên</option>
              <option value="UT1">Nhóm UT1 (+2,00)</option>
              <option value="UT2">Nhóm UT2 (+1,00)</option>
            </select>
          </div>
          {[
            [10, conduct10, setConduct10],
            [11, conduct11, setConduct11],
            [12, conduct12, setConduct12],
          ].map(([g, val, setter]: any) => (
            <div key={g}>
              <label className="block text-xs font-semibold text-slate-600 mb-1">
                Hạnh kiểm lớp {g}
              </label>
              <select
                value={val}
                onChange={(e) => setter(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm bg-white"
              >
                <option value="Tốt">Tốt</option>
                <option value="Khá">Khá</option>
                <option value="Trung bình">Trung bình</option>
                <option value="Yếu">Yếu</option>
              </select>
            </div>
          ))}
        </div>

        {/* Bảng nhập 13 môn x 3 lớp */}
        <div className="mt-5 overflow-x-auto">
          <table className="w-full text-sm border-collapse">
            <thead>
              <tr className="bg-slate-100 text-slate-700">
                <th className="py-2.5 px-3 text-left rounded-tl-lg">Môn học</th>
                <th className="py-2.5 px-3 text-center w-28">CN Lớp 10</th>
                <th className="py-2.5 px-3 text-center w-28">CN Lớp 11</th>
                <th className="py-2.5 px-3 text-center w-28">CN Lớp 12</th>
                <th className="py-2.5 px-3 text-center w-28 rounded-tr-lg">ĐTB 3 năm</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200">
              {SUBJECT_ORDER.map((subj) => (
                <tr key={subj} className="hover:bg-slate-50">
                  <td className="py-2 px-3 font-medium text-slate-800">{SUBJECT_NAMES[subj]}</td>
                  {[10, 11, 12].map((g) => (
                    <td key={g} className="py-1.5 px-2 text-center">
                      <input
                        type="number"
                        step="0.1"
                        min="0"
                        max="10"
                        value={scores[g]?.[subj] ?? ""}
                        onChange={(e) => setCell(g, subj, e.target.value)}
                        placeholder="—"
                        className="w-20 text-center px-2 py-1 rounded border border-slate-300 focus:border-primary focus:outline-none"
                      />
                    </td>
                  ))}
                  <td className="py-2 px-3 text-center font-bold text-primary">
                    {subjectAvgs[subj] !== undefined ? subjectAvgs[subj].toFixed(2) : "—"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Kết quả tổ hợp & Ngành phù hợp */}
      <div className="grid lg:grid-cols-12 gap-6">
        <div className="lg:col-span-5 bg-white rounded-2xl border border-slate-200 p-5 shadow-sm">
          <h2 className="font-bold text-primary-dark text-lg mb-3">
            Điểm các tổ hợp của bạn ({combinations.length})
          </h2>
          {combinations.length === 0 ? (
            <p className="text-sm text-slate-500">
              Hãy nhập đủ điểm 3 năm cho ít nhất 3 môn thuộc một tổ hợp.
            </p>
          ) : (
            <div className="max-h-[460px] overflow-y-auto divide-y divide-slate-100">
              {combinations.map((c) => (
                <div key={c.combo_code} className="py-2.5 flex items-center justify-between text-sm">
                  <div>
                    <span className="font-bold text-primary">{c.combo_code}</span>
                    <div className="text-xs text-slate-500">
                      {c.subjects.map((s) => SUBJECT_NAMES[s]).join(" • ")}
                    </div>
                  </div>
                  <div className="text-right">
                    <div className="font-bold text-slate-900">{c.total_score.toFixed(2)}</div>
                    <div className="text-[11px] text-slate-500">
                      3 môn: {c.three_subject_score.toFixed(2)} + ƯT: {c.priority_score.toFixed(2)}
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="lg:col-span-7 bg-white rounded-2xl border border-slate-200 p-5 shadow-sm">
          <h2 className="font-bold text-primary-dark text-lg mb-3">
            Gợi ý ngành phù hợp theo điểm chuẩn tham khảo ({matchingMajors.length})
          </h2>
          <div className="max-h-[460px] overflow-y-auto space-y-2.5">
            {matchingMajors.map((m) => {
              const badgeColor =
                m.label === "Cao"
                  ? "bg-emerald-100 text-emerald-800"
                  : m.label === "Khá"
                  ? "bg-blue-100 text-blue-800"
                  : m.label === "Thấp"
                  ? "bg-amber-100 text-amber-800"
                  : "bg-red-100 text-red-700";
              return (
                <div
                  key={m.code}
                  className="p-3.5 rounded-xl border border-slate-200 flex flex-wrap items-center justify-between gap-2"
                >
                  <div>
                    <div className="font-semibold text-slate-900">
                      <span className="font-mono text-xs text-primary mr-2">[{m.code}]</span>
                      {m.name}
                    </div>
                    <div className="text-xs text-slate-500 mt-0.5">
                      Tổ hợp tốt nhất: <strong>{m.best.combo_code}</strong> • Điểm chuẩn tham khảo:{" "}
                      <strong>{m.benchmark.toFixed(2)}</strong>
                    </div>
                  </div>
                  <div className="text-right flex items-center gap-3">
                    <div>
                      <div className="font-bold text-base text-primary-dark">
                        {m.best.total_score.toFixed(2)}
                      </div>
                      <div className="text-[11px] text-slate-500">
                        {m.diff >= 0 ? `+${m.diff.toFixed(2)}` : m.diff.toFixed(2)}
                      </div>
                    </div>
                    <span className={`text-xs font-semibold px-2.5 py-1 rounded-full ${badgeColor}`}>
                      {m.label}
                    </span>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </div>
    </div>
  );
}
