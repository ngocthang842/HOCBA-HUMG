import { describe, expect, it } from "vitest";
import {
  calcAllCombinations,
  calcCombinationScore,
  calcPriorityScore,
  calcSubjectAvg,
  calcSubjectAverages,
  getProbabilityLabel,
  isConductEligible,
  pickBestComboForMajor,
  round2,
} from "./scoring";

describe("MDA Scoring Engine (20 cases identical to Python backend/app/scoring.py)", () => {
  it("01. round2 half-up", () => {
    expect(round2(8.125)).toBe(8.13);
    expect(round2(8.124)).toBe(8.12);
  });

  it("02. calcSubjectAvg exact", () => {
    expect(calcSubjectAvg(8.0, 8.5, 9.0)).toBe(8.5);
  });

  it("03. calcSubjectAvg repeating decimal", () => {
    expect(calcSubjectAvg(8.0, 8.0, 9.0)).toBe(8.33);
  });

  it("04. calcSubjectAvg missing grade", () => {
    expect(calcSubjectAvg(8.0, null, 9.0)).toBeNull();
  });

  it("05. calcSubjectAvg invalid out of range", () => {
    expect(() => calcSubjectAvg(8.0, 10.5, 9.0)).toThrow();
  });

  it("06. priority below 22.5 full bonus", () => {
    expect(calcPriorityScore(22.49, "KV1", "UT1")).toBe(2.75);
  });

  it("07. priority exact boundary 22.5", () => {
    expect(calcPriorityScore(22.5, "KV1", "UT1")).toBe(2.75);
  });

  it("08. priority linear reduction at 26.25", () => {
    expect(calcPriorityScore(26.25, "KV3", "UT1")).toBe(1.0);
  });

  it("09. priority linear reduction KV2-NT at 25.5", () => {
    expect(calcPriorityScore(25.5, "KV2-NT", "NONE")).toBe(0.3);
  });

  it("10. priority at 30.0 is zero", () => {
    expect(calcPriorityScore(30.0, "KV1", "UT1")).toBe(0.0);
  });

  it("11. total score capped at 30", () => {
    const res = calcCombinationScore("A00", { TOAN: 9.9, LY: 9.9, HOA: 9.9 }, "KV1", "UT1");
    expect(res).not.toBeNull();
    expect(res!.total_score).toBeLessThanOrEqual(30.0);
  });

  it("12. eligibility boundary 18.0 passes", () => {
    const res = calcCombinationScore(
      "A00",
      { TOAN: 6.0, LY: 6.0, HOA: 6.0 },
      "KV3",
      "NONE",
      "Khá",
      "Tốt",
      "Khá"
    );
    expect(res!.three_subject_score).toBe(18.0);
    expect(res!.is_eligible).toBe(true);
  });

  it("13. eligibility below 18.0 fails even with priority", () => {
    const res = calcCombinationScore(
      "A00",
      { TOAN: 5.9, LY: 6.0, HOA: 6.0 },
      "KV1",
      "UT1",
      "Tốt",
      "Tốt",
      "Tốt"
    );
    expect(res!.total_score).toBeGreaterThan(18.0);
    expect(res!.is_eligible).toBe(false);
  });

  it("14. conduct Trung bình disqualifies", () => {
    expect(isConductEligible("Tốt", "Trung bình", "Tốt")).toBe(false);
    const res = calcCombinationScore(
      "A00",
      { TOAN: 9.0, LY: 9.0, HOA: 9.0 },
      "KV3",
      "NONE",
      "Tốt",
      "Trung bình",
      "Tốt"
    );
    expect(res!.is_eligible).toBe(false);
  });

  it("15. probability label Cao", () => {
    expect(getProbabilityLabel(24.0, 23.0, true)).toBe("Cao");
  });

  it("16. probability label Khá bounds", () => {
    expect(getProbabilityLabel(23.99, 23.0, true)).toBe("Khá");
    expect(getProbabilityLabel(22.0, 23.0, true)).toBe("Khá");
  });

  it("17. probability label Thấp", () => {
    expect(getProbabilityLabel(21.99, 23.0, true)).toBe("Thấp");
  });

  it("18. probability label ineligible", () => {
    expect(getProbabilityLabel(25.0, 20.0, false)).toBe("Chưa đủ điều kiện");
  });

  it("19. deduplicate A10 and X05", () => {
    const dedup = calcAllCombinations(
      { TOAN: 8.0, LY: 8.0, KTPL: 8.0 },
      "KV3",
      "NONE",
      "Tốt",
      "Tốt",
      "Tốt",
      undefined,
      true
    );
    expect(dedup.length).toBe(1);
    expect(dedup[0].codes).toContain("A10");
    expect(dedup[0].codes).toContain("X05");
  });

  it("20. pickBestComboForMajor", () => {
    const avgs = calcSubjectAverages({
      10: { TOAN: 8.0, LY: 7.0, ANH: 9.0, VAN: 7.5 },
      11: { TOAN: 8.0, LY: 7.0, ANH: 9.0, VAN: 7.5 },
      12: { TOAN: 8.0, LY: 7.0, ANH: 9.0, VAN: 7.5 },
    });
    const best = pickBestComboForMajor(["A01", "D01"], avgs);
    expect(best!.combo_code).toBe("D01");
    expect(best!.total_score).toBe(24.5);
  });
});
