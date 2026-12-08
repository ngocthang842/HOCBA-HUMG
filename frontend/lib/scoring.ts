export const AREA_POINTS: Record<string, number> = {
  KV1: 0.75,
  "KV2-NT": 0.5,
  KV2: 0.25,
  KV3: 0.0,
};

export const GROUP_POINTS: Record<string, number> = {
  UT1: 2.0,
  UT2: 1.0,
  NONE: 0.0,
};

export const VALID_CONDUCTS = new Set(["Tốt", "Khá"]);

export const SUBJECT_NAMES: Record<string, string> = {
  TOAN: "Toán",
  VAN: "Ngữ văn",
  ANH: "Tiếng Anh",
  LY: "Vật lí",
  HOA: "Hóa học",
  SINH: "Sinh học",
  SU: "Lịch sử",
  DIA: "Địa lí",
  KTPL: "Giáo dục kinh tế và pháp luật (GDCD)",
  TIN: "Tin học",
  CNCN: "Công nghệ công nghiệp",
  CNNN: "Công nghệ nông nghiệp",
  TRUNG: "Tiếng Trung",
};

export const SUBJECT_ORDER = [
  "TOAN",
  "VAN",
  "ANH",
  "LY",
  "HOA",
  "SINH",
  "SU",
  "DIA",
  "KTPL",
  "TIN",
  "CNCN",
  "CNNN",
  "TRUNG",
] as const;

export const COMBINATION_SUBJECTS: Record<string, string[]> = {
  A00: ["TOAN", "LY", "HOA"],
  A01: ["TOAN", "LY", "ANH"],
  A02: ["TOAN", "LY", "SINH"],
  A03: ["TOAN", "LY", "SU"],
  A04: ["TOAN", "LY", "DIA"],
  A05: ["TOAN", "HOA", "SU"],
  A06: ["TOAN", "HOA", "DIA"],
  A10: ["TOAN", "LY", "KTPL"],
  A11: ["TOAN", "HOA", "KTPL"],
  B00: ["TOAN", "HOA", "SINH"],
  B03: ["TOAN", "SINH", "VAN"],
  B08: ["TOAN", "SINH", "ANH"],
  C01: ["VAN", "TOAN", "LY"],
  C02: ["VAN", "TOAN", "HOA"],
  C03: ["VAN", "TOAN", "SU"],
  C04: ["VAN", "TOAN", "DIA"],
  C14: ["VAN", "TOAN", "KTPL"],
  D01: ["VAN", "TOAN", "ANH"],
  D04: ["VAN", "TOAN", "TRUNG"],
  D07: ["TOAN", "HOA", "ANH"],
  D09: ["TOAN", "SU", "ANH"],
  D10: ["TOAN", "DIA", "ANH"],
  D84: ["TOAN", "KTPL", "ANH"],
  X01: ["TOAN", "VAN", "KTPL"],
  X02: ["TOAN", "VAN", "TIN"],
  X03: ["TOAN", "VAN", "CNCN"],
  X05: ["TOAN", "LY", "KTPL"],
  X06: ["TOAN", "LY", "TIN"],
  X07: ["TOAN", "LY", "CNCN"],
  X10: ["TOAN", "HOA", "TIN"],
  X11: ["TOAN", "HOA", "CNCN"],
  X25: ["TOAN", "ANH", "KTPL"],
  X26: ["TOAN", "ANH", "TIN"],
  X27: ["TOAN", "ANH", "CNCN"],
};

export function round2(value: number): number {
  const sign = value < 0 ? -1 : 1;
  const abs = Math.abs(value);
  return (sign * Math.round((abs + 1e-12) * 100)) / 100;
}

export function calcSubjectAvg(
  cn10: number | null | undefined,
  cn11: number | null | undefined,
  cn12: number | null | undefined
): number | null {
  if (cn10 == null || cn11 == null || cn12 == null) return null;
  if (Number.isNaN(cn10) || Number.isNaN(cn11) || Number.isNaN(cn12)) return null;
  for (const v of [cn10, cn11, cn12]) {
    if (v < 0 || v > 10) {
      throw new Error(`Điểm môn học không hợp lệ: ${v}`);
    }
  }
  return round2((cn10 + cn11 + cn12) / 3.0);
}

export function calcSubjectAverages(
  scoresByGrade: Record<number, Record<string, number | null | undefined>>
): Record<string, number> {
  const subjects = new Set<string>();
  for (const g of [10, 11, 12]) {
    Object.keys(scoresByGrade[g] || {}).forEach((s) => subjects.add(s));
  }
  const avgs: Record<string, number> = {};
  subjects.forEach((subj) => {
    const avg = calcSubjectAvg(
      scoresByGrade[10]?.[subj],
      scoresByGrade[11]?.[subj],
      scoresByGrade[12]?.[subj]
    );
    if (avg !== null) avgs[subj] = avg;
  });
  return avgs;
}

export function calcPriorityScore(
  threeSubjectScore: number,
  priorityArea = "KV3",
  priorityGroup = "NONE"
): number {
  const base = (AREA_POINTS[priorityArea] ?? 0) + (GROUP_POINTS[priorityGroup] ?? 0);
  if (base <= 0 || threeSubjectScore >= 30.0) return 0.0;
  if (threeSubjectScore >= 22.5) {
    const reduced = ((30.0 - threeSubjectScore) / 7.5) * base;
    return Math.max(0.0, round2(reduced));
  }
  return round2(base);
}

export function isConductEligible(c10: string, c11: string, c12: string): boolean {
  return VALID_CONDUCTS.has(c10) && VALID_CONDUCTS.has(c11) && VALID_CONDUCTS.has(c12);
}

export type ProbabilityLabel = "Cao" | "Khá" | "Thấp" | "Chưa đủ điều kiện";

export function getProbabilityLabel(
  totalScore: number,
  benchmark: number,
  isEligible: boolean
): ProbabilityLabel {
  if (!isEligible) return "Chưa đủ điều kiện";
  if (totalScore >= round2(benchmark + 1.0)) return "Cao";
  if (totalScore >= round2(benchmark - 1.0)) return "Khá";
  return "Thấp";
}

export interface CombinationResult {
  combo_code: string;
  codes: string[];
  subjects: string[];
  subject_scores: Record<string, number>;
  three_subject_score: number;
  priority_score: number;
  total_score: number;
  is_eligible: boolean;
  math_avg: number;
}

export function calcCombinationScore(
  comboCode: string,
  subjectAvgs: Record<string, number>,
  priorityArea = "KV3",
  priorityGroup = "NONE",
  conduct10 = "Tốt",
  conduct11 = "Tốt",
  conduct12 = "Tốt",
  combinationsMap: Record<string, string[]> = COMBINATION_SUBJECTS
): CombinationResult | null {
  const reqSubjects = combinationsMap[comboCode];
  if (!reqSubjects) return null;
  if (!reqSubjects.every((s) => subjectAvgs[s] !== undefined)) return null;

  const subjectScores: Record<string, number> = {};
  let sum = 0;
  for (const s of reqSubjects) {
    subjectScores[s] = subjectAvgs[s];
    sum += subjectAvgs[s];
  }
  const threeScore = round2(sum);
  const prioScore = calcPriorityScore(threeScore, priorityArea, priorityGroup);
  const total = Math.min(30.0, round2(threeScore + prioScore));
  const eligible = threeScore >= 18.0 && isConductEligible(conduct10, conduct11, conduct12);

  return {
    combo_code: comboCode,
    codes: [comboCode],
    subjects: [...reqSubjects],
    subject_scores: subjectScores,
    three_subject_score: threeScore,
    priority_score: prioScore,
    total_score: total,
    is_eligible: eligible,
    math_avg: subjectAvgs["TOAN"] ?? 0,
  };
}

export function calcAllCombinations(
  subjectAvgs: Record<string, number>,
  priorityArea = "KV3",
  priorityGroup = "NONE",
  conduct10 = "Tốt",
  conduct11 = "Tốt",
  conduct12 = "Tốt",
  combinationsMap: Record<string, string[]> = COMBINATION_SUBJECTS,
  deduplicateSameSubjects = false
): CombinationResult[] {
  const results: CombinationResult[] = [];
  for (const code of Object.keys(combinationsMap)) {
    const res = calcCombinationScore(
      code,
      subjectAvgs,
      priorityArea,
      priorityGroup,
      conduct10,
      conduct11,
      conduct12,
      combinationsMap
    );
    if (res) results.push(res);
  }

  results.sort((a, b) =>
    b.total_score !== a.total_score
      ? b.total_score - a.total_score
      : a.combo_code.localeCompare(b.combo_code)
  );

  if (!deduplicateSameSubjects) return results;

  const grouped = new Map<string, CombinationResult>();
  for (const r of results) {
    const key = [...r.subjects].sort().join("|");
    const existing = grouped.get(key);
    if (!existing) {
      grouped.set(key, { ...r, codes: [r.combo_code] });
    } else {
      existing.codes.push(r.combo_code);
      existing.combo_code = existing.codes.join(" / ");
    }
  }
  return Array.from(grouped.values());
}

export function pickBestComboForMajor(
  acceptedCombos: string[],
  subjectAvgs: Record<string, number>,
  priorityArea = "KV3",
  priorityGroup = "NONE",
  conduct10 = "Tốt",
  conduct11 = "Tốt",
  conduct12 = "Tốt",
  combinationsMap: Record<string, string[]> = COMBINATION_SUBJECTS
): CombinationResult | null {
  let best: CombinationResult | null = null;
  for (const code of acceptedCombos) {
    const res = calcCombinationScore(
      code,
      subjectAvgs,
      priorityArea,
      priorityGroup,
      conduct10,
      conduct11,
      conduct12,
      combinationsMap
    );
    if (!res) continue;
    if (!best || res.total_score > best.total_score) {
      best = res;
    }
  }
  return best;
}
