import pytest

from app.scoring import (
    calc_all_combinations,
    calc_combination_score,
    calc_priority_score,
    calc_subject_avg,
    calc_subject_averages,
    get_probability_label,
    is_conduct_eligible,
    pick_best_combo_for_major,
    round2,
)


def test_01_round2_half_up():
    assert round2(8.125) == 8.13
    assert round2(8.124) == 8.12


def test_02_subject_avg_exact():
    assert calc_subject_avg(8.0, 8.5, 9.0) == 8.50


def test_03_subject_avg_repeating_decimal():
    assert calc_subject_avg(8.0, 8.0, 9.0) == 8.33


def test_04_subject_avg_missing_grade():
    assert calc_subject_avg(8.0, None, 9.0) is None


def test_05_subject_avg_invalid_out_of_range():
    with pytest.raises(ValueError):
        calc_subject_avg(8.0, 10.5, 9.0)


def test_06_priority_below_22_5_full_bonus():
    assert calc_priority_score(22.49, "KV1", "UT1") == 2.75


def test_07_priority_exact_boundary_22_5():
    # ((30 - 22.5) / 7.5) * 2.75 = 1.0 * 2.75 = 2.75
    assert calc_priority_score(22.5, "KV1", "UT1") == 2.75


def test_08_priority_linear_reduction_at_26_25():
    # ((30 - 26.25) / 7.5) * 2.0 = 0.5 * 2.0 = 1.00
    assert calc_priority_score(26.25, "KV3", "UT1") == 1.00


def test_09_priority_linear_reduction_kv2nt_at_25_5():
    # ((30 - 25.5) / 7.5) * 0.5 = 0.6 * 0.5 = 0.30
    assert calc_priority_score(25.5, "KV2-NT", "NONE") == 0.30


def test_10_priority_at_30_is_zero():
    assert calc_priority_score(30.0, "KV1", "UT1") == 0.00


def test_11_total_score_capped_at_30():
    avgs = {"TOAN": 9.9, "LY": 9.9, "HOA": 9.9}  # sum = 29.7
    res = calc_combination_score("A00", avgs, "KV1", "UT1")
    assert res is not None
    assert res.total_score <= 30.0


def test_12_eligibility_boundary_18_0_passes():
    avgs = {"TOAN": 6.0, "LY": 6.0, "HOA": 6.0}
    res = calc_combination_score("A00", avgs, "KV3", "NONE", "Khá", "Tốt", "Khá")
    assert res is not None
    assert res.three_subject_score == 18.0
    assert res.is_eligible is True


def test_13_eligibility_below_18_0_fails_even_with_priority():
    avgs = {"TOAN": 5.9, "LY": 6.0, "HOA": 6.0}  # sum = 17.90
    res = calc_combination_score("A00", avgs, "KV1", "UT1", "Tốt", "Tốt", "Tốt")
    assert res is not None
    assert res.total_score > 18.0
    assert res.is_eligible is False


def test_14_conduct_trung_binh_disqualifies():
    assert is_conduct_eligible("Tốt", "Trung bình", "Tốt") is False
    avgs = {"TOAN": 9.0, "LY": 9.0, "HOA": 9.0}
    res = calc_combination_score("A00", avgs, "KV3", "NONE", "Tốt", "Trung bình", "Tốt")
    assert res is not None and res.is_eligible is False


def test_15_probability_label_cao():
    assert get_probability_label(24.0, 23.0, True) == "Cao"


def test_16_probability_label_kha_bounds():
    assert get_probability_label(23.99, 23.0, True) == "Khá"
    assert get_probability_label(22.00, 23.0, True) == "Khá"


def test_17_probability_label_thap():
    assert get_probability_label(21.99, 23.0, True) == "Thấp"


def test_18_probability_label_ineligible():
    assert get_probability_label(25.0, 20.0, False) == "Chưa đủ điều kiện"


def test_19_deduplicate_a10_and_x05():
    avgs = {"TOAN": 8.0, "LY": 8.0, "KTPL": 8.0}
    dedup = calc_all_combinations(avgs, deduplicate_same_subjects=True)
    assert len(dedup) == 1
    assert "A10" in dedup[0]["codes"] and "X05" in dedup[0]["codes"]


def test_20_pick_best_combo_for_major():
    scores = {
        10: {"TOAN": 8.0, "LY": 7.0, "ANH": 9.0, "VAN": 7.5},
        11: {"TOAN": 8.0, "LY": 7.0, "ANH": 9.0, "VAN": 7.5},
        12: {"TOAN": 8.0, "LY": 7.0, "ANH": 9.0, "VAN": 7.5},
    }
    avgs = calc_subject_averages(scores)
    best = pick_best_combo_for_major(["A01", "D01"], avgs)
    assert best is not None
    assert best.combo_code == "D01"
    assert best.total_score == 24.50
