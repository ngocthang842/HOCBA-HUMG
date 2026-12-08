from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from typing import Dict, Iterable, List, Optional, Tuple

AREA_POINTS: Dict[str, float] = {
    "KV1": 0.75,
    "KV2-NT": 0.5,
    "KV2": 0.25,
    "KV3": 0.0,
}

GROUP_POINTS: Dict[str, float] = {
    "UT1": 2.0,
    "UT2": 1.0,
    "NONE": 0.0,
}

VALID_CONDUCTS = {"Tốt", "Khá"}
ALL_CONDUCTS = {"Tốt", "Khá", "Trung bình", "Yếu"}

COMBINATION_SUBJECTS: Dict[str, List[str]] = {
    "A00": ["TOAN", "LY", "HOA"],
    "A01": ["TOAN", "LY", "ANH"],
    "A02": ["TOAN", "LY", "SINH"],
    "A03": ["TOAN", "LY", "SU"],
    "A04": ["TOAN", "LY", "DIA"],
    "A05": ["TOAN", "HOA", "SU"],
    "A06": ["TOAN", "HOA", "DIA"],
    "A10": ["TOAN", "LY", "KTPL"],
    "A11": ["TOAN", "HOA", "KTPL"],
    "B00": ["TOAN", "HOA", "SINH"],
    "B03": ["TOAN", "SINH", "VAN"],
    "B08": ["TOAN", "SINH", "ANH"],
    "C01": ["VAN", "TOAN", "LY"],
    "C02": ["VAN", "TOAN", "HOA"],
    "C03": ["VAN", "TOAN", "SU"],
    "C04": ["VAN", "TOAN", "DIA"],
    "C14": ["VAN", "TOAN", "KTPL"],
    "D01": ["VAN", "TOAN", "ANH"],
    "D04": ["VAN", "TOAN", "TRUNG"],
    "D07": ["TOAN", "HOA", "ANH"],
    "D09": ["TOAN", "SU", "ANH"],
    "D10": ["TOAN", "DIA", "ANH"],
    "D84": ["TOAN", "KTPL", "ANH"],
    "X01": ["TOAN", "VAN", "KTPL"],
    "X02": ["TOAN", "VAN", "TIN"],
    "X03": ["TOAN", "VAN", "CNCN"],
    "X05": ["TOAN", "LY", "KTPL"],
    "X06": ["TOAN", "LY", "TIN"],
    "X07": ["TOAN", "LY", "CNCN"],
    "X10": ["TOAN", "HOA", "TIN"],
    "X11": ["TOAN", "HOA", "CNCN"],
    "X25": ["TOAN", "ANH", "KTPL"],
    "X26": ["TOAN", "ANH", "TIN"],
    "X27": ["TOAN", "ANH", "CNCN"],
}


def round2(value: float) -> float:
    """Round half-up to 2 decimal places consistently with TypeScript scoring.ts."""
    d = Decimal(str(value))
    return float(d.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def calc_subject_avg(cn10: Optional[float], cn11: Optional[float], cn12: Optional[float]) -> Optional[float]:
    if cn10 is None or cn11 is None or cn12 is None:
        return None
    for v in (cn10, cn11, cn12):
        if v < 0.0 or v > 10.0:
            raise ValueError(f"Điểm môn học không hợp lệ: {v}")
    return round2((cn10 + cn11 + cn12) / 3.0)


def calc_subject_averages(
    scores_by_grade: Dict[int, Dict[str, Optional[float]]]
) -> Dict[str, float]:
    """scores_by_grade: {10: {TOAN: 8.0, ...}, 11: {...}, 12: {...}} -> {TOAN: 8.17, ...}"""
    subjects = set()
    for g in (10, 11, 12):
        subjects.update(scores_by_grade.get(g, {}).keys())

    avgs: Dict[str, float] = {}
    for subj in subjects:
        s10 = scores_by_grade.get(10, {}).get(subj)
        s11 = scores_by_grade.get(11, {}).get(subj)
        s12 = scores_by_grade.get(12, {}).get(subj)
        avg = calc_subject_avg(s10, s11, s12)
        if avg is not None:
            avgs[subj] = avg
    return avgs


def calc_priority_score(
    three_subject_score: float,
    priority_area: str = "KV3",
    priority_group: str = "NONE",
) -> float:
    base = AREA_POINTS.get(priority_area, 0.0) + GROUP_POINTS.get(priority_group, 0.0)
    if base <= 0.0 or three_subject_score >= 30.0:
        return 0.0
    if three_subject_score >= 22.5:
        reduced = ((30.0 - three_subject_score) / 7.5) * base
        return max(0.0, round2(reduced))
    return round2(base)


def is_conduct_eligible(conduct_10: str, conduct_11: str, conduct_12: str) -> bool:
    return (
        conduct_10 in VALID_CONDUCTS
        and conduct_11 in VALID_CONDUCTS
        and conduct_12 in VALID_CONDUCTS
    )


def get_probability_label(
    total_score: float,
    benchmark: float,
    is_eligible: bool,
) -> str:
    if not is_eligible:
        return "Chưa đủ điều kiện"
    if total_score >= round2(benchmark + 1.0):
        return "Cao"
    if total_score >= round2(benchmark - 1.0):
        return "Khá"
    return "Thấp"


@dataclass
class CombinationResult:
    combo_code: str
    subjects: List[str]
    subject_scores: Dict[str, float]
    three_subject_score: float
    priority_score: float
    total_score: float
    is_eligible: bool
    math_avg: float


def calc_combination_score(
    combo_code: str,
    subject_avgs: Dict[str, float],
    priority_area: str = "KV3",
    priority_group: str = "NONE",
    conduct_10: str = "Tốt",
    conduct_11: str = "Tốt",
    conduct_12: str = "Tốt",
    combinations_map: Optional[Dict[str, List[str]]] = None,
) -> Optional[CombinationResult]:
    cmap = combinations_map or COMBINATION_SUBJECTS
    req_subjects = cmap.get(combo_code)
    if not req_subjects:
        return None
    if not all(s in subject_avgs for s in req_subjects):
        return None

    subj_scores = {s: subject_avgs[s] for s in req_subjects}
    three_score = round2(sum(subj_scores.values()))
    prio_score = calc_priority_score(three_score, priority_area, priority_group)
    total = min(30.0, round2(three_score + prio_score))
    eligible = three_score >= 18.0 and is_conduct_eligible(conduct_10, conduct_11, conduct_12)
    return CombinationResult(
        combo_code=combo_code,
        subjects=list(req_subjects),
        subject_scores=subj_scores,
        three_subject_score=three_score,
        priority_score=prio_score,
        total_score=total,
        is_eligible=eligible,
        math_avg=subject_avgs.get("TOAN", 0.0),
    )


def calc_all_combinations(
    subject_avgs: Dict[str, float],
    priority_area: str = "KV3",
    priority_group: str = "NONE",
    conduct_10: str = "Tốt",
    conduct_11: str = "Tốt",
    conduct_12: str = "Tốt",
    combinations_map: Optional[Dict[str, List[str]]] = None,
    deduplicate_same_subjects: bool = False,
) -> List[dict]:
    cmap = combinations_map or COMBINATION_SUBJECTS
    results: List[CombinationResult] = []
    for code in cmap:
        res = calc_combination_score(
            code,
            subject_avgs,
            priority_area,
            priority_group,
            conduct_10,
            conduct_11,
            conduct_12,
            cmap,
        )
        if res is not None:
            results.append(res)

    results.sort(key=lambda r: (-r.total_score, r.combo_code))

    if not deduplicate_same_subjects:
        return [
            {
                "combo_code": r.combo_code,
                "codes": [r.combo_code],
                "subjects": r.subjects,
                "subject_scores": r.subject_scores,
                "three_subject_score": r.three_subject_score,
                "priority_score": r.priority_score,
                "total_score": r.total_score,
                "is_eligible": r.is_eligible,
            }
            for r in results
        ]

    # Merge identical 3-subject sets (e.g. A10 and X05 -> "A10 / X05")
    grouped: Dict[Tuple[str, ...], dict] = {}
    for r in results:
        key = tuple(sorted(r.subjects))
        if key not in grouped:
            grouped[key] = {
                "combo_code": r.combo_code,
                "codes": [r.combo_code],
                "subjects": r.subjects,
                "subject_scores": r.subject_scores,
                "three_subject_score": r.three_subject_score,
                "priority_score": r.priority_score,
                "total_score": r.total_score,
                "is_eligible": r.is_eligible,
            }
        else:
            grouped[key]["codes"].append(r.combo_code)
            grouped[key]["combo_code"] = " / ".join(grouped[key]["codes"])
    return list(grouped.values())


def pick_best_combo_for_major(
    accepted_combos: Iterable[str],
    subject_avgs: Dict[str, float],
    priority_area: str = "KV3",
    priority_group: str = "NONE",
    conduct_10: str = "Tốt",
    conduct_11: str = "Tốt",
    conduct_12: str = "Tốt",
    combinations_map: Optional[Dict[str, List[str]]] = None,
) -> Optional[CombinationResult]:
    best: Optional[CombinationResult] = None
    for code in accepted_combos:
        res = calc_combination_score(
            code,
            subject_avgs,
            priority_area,
            priority_group,
            conduct_10,
            conduct_11,
            conduct_12,
            combinations_map,
        )
        if res is None:
            continue
        if best is None or res.total_score > best.total_score:
            best = res
    return best
