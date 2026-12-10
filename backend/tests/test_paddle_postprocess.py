from pathlib import Path

from app.ocr.factory import get_provider
from app.ocr.paddle_provider import PaddleProvider, _merge_same_cell_subject_boxes
from app.ocr.preprocess import normalize_document_to_jpeg
from app.ocr.subject_mapping import (
    canonicalize_subject_text,
    clean_class_name,
    clean_student_name,
    parse_hocba_score,
)


def test_vietnamese_subject_postprocessing_glitches():
    assert canonicalize_subject_text("giáo dục c kin tế") == ("Giáo dục kinh tế và pháp luật", "KTPL")
    assert canonicalize_subject_text("Giáo dục nc kin ị ậố") == ("Giáo dục kinh tế và pháp luật", "KTPL")
    assert canonicalize_subject_text("Giáo dục Đc kinh tế ị uậố") == ("Giáo dục kinh tế và pháp luật", "KTPL")
    assert canonicalize_subject_text("Giáo dục gc kin tế ph p uật") == ("Giáo dục kinh tế và pháp luật", "KTPL")
    assert canonicalize_subject_text("Giáo dụcg tdụ ấố") == ("Giáo dục kinh tế và pháp luật", "KTPL")
    assert canonicalize_subject_text("Giáo ndụ dục ấố") == ("Giáo dục kinh tế và pháp luật", "KTPL")
    assert canonicalize_subject_text("Giáo KT PL") == ("Giáo dục kinh tế và pháp luật", "KTPL")
    assert canonicalize_subject_text("KTPL") == ("Giáo dục kinh tế và pháp luật", "KTPL")
    assert canonicalize_subject_text("GDKT&PL") == ("Giáo dục kinh tế và pháp luật", "KTPL")
    assert canonicalize_subject_text("Ngoại ngữ 1Tiếng Anh)") == ("Ngoại ngữ 1 (Tiếng Anh)", "ANH")
    assert canonicalize_subject_text("Ngoại ngữ 2Tiếng Pháp)") == ("Ngoại ngữ 2 (Tiếng Pháp)", None)
    assert canonicalize_subject_text("Tiếng Nhật") == ("Tiếng Nhật", None)
    assert canonicalize_subject_text("Giáoục cục cht", is_pass_fail=True) == ("Giáo dục thể chất", None)
    assert canonicalize_subject_text("Hoại  trải nghimông ghiệp", is_pass_fail=True) == (
        "Hoạt động trải nghiệm, hướng nghiệp",
        None,
    )
    assert canonicalize_subject_text("i dung giá dục c địa phương", is_pass_fail=True) == (
        "Nội dung giáo dục của địa phương",
        None,
    )


def test_header_and_score_postprocessing():
    assert clean_student_name("Họ và tên: Đinh Vănn Anh") == "Đinh Văn Anh"
    assert clean_class_name("121A14") == ("12A14", 12)
    assert clean_class_name("Li12B") == ("12B", 12)
    assert clean_class_name("1OA4") == ("10A4", 10)
    assert parse_hocba_score("8,5") == ("8.5", 8.5, False)
    assert parse_hocba_score("86") == ("8.6", 8.6, False)
    assert parse_hocba_score("Đạt") == ("Đ", None, True)


def test_paddle_provider_end_to_end_real_transcript():
    provider = get_provider()
    assert isinstance(provider, PaddleProvider)

    sample = Path(
        r"C:\Hệ thống học bạ\HocBa_NhanDien_Package\HocBa_NhanDien_Package\Tap_Test_Chot_25_Anh\DL3_NTYN_12.jpg"
    )
    if not sample.exists():
        return
    jpg = normalize_document_to_jpeg(sample.read_bytes())
    res = provider.extract(jpg)

    assert res.grade_level == 12
    assert res.class_name == "12A1"
    by_code = {s.code: s for s in res.subjects}
    assert by_code["TOAN"].hk1 == 9.6
    assert by_code["TOAN"].hk2 == 8.9
    assert by_code["TOAN"].cn == 9.1
    assert by_code["KTPL"].hk1 == 8.0
    assert by_code["KTPL"].hk2 == 8.9
    assert by_code["KTPL"].cn == 8.6
    assert by_code["ANH"].cn == 9.3
    assert by_code["TOAN"].cell_bbox is not None
    assert len(by_code["TOAN"].cell_bbox) == 4


def test_merge_overlapping_dotted_subject_cell():
    assert canonicalize_subject_text("Ngạ ngữ Angnh")[1] == "ANH"

    b_lich_su = {"class_name": "ten_mon", "raw_text": "Lịch sử", "det_conf": 0.90, "ocr_conf": 0.98, "bbox": [99.0, 441.0, 167.0, 459.0]}
    b_ngoai_ngu = {"class_name": "ten_mon", "raw_text": "Ngoại ngữ", "det_conf": 0.91, "ocr_conf": 0.95, "bbox": [86.6, 477.0, 179.8, 495.9]}
    b_dotted_ghost = {"class_name": "ten_mon", "raw_text": "Ngạ ngữ Angnh", "det_conf": 0.62, "ocr_conf": 0.59, "bbox": [85.8, 486.9, 179.3, 510.3]}
    b_cong_nghe = {"class_name": "ten_mon", "raw_text": "Công nghệ", "det_conf": 0.90, "ocr_conf": 0.96, "bbox": [85.3, 527.4, 180.6, 547.0]}
    b_the_duc = {"class_name": "ten_mon", "raw_text": "Giáo dục thể chất", "det_conf": 0.92, "ocr_conf": 0.96, "bbox": [59.0, 567.0, 206.0, 589.0]}

    all_dets = [b_lich_su, b_ngoai_ngu, b_dotted_ghost, b_cong_nghe, b_the_duc]
    merged, _ = _merge_same_cell_subject_boxes(list(all_dets), all_dets)

    assert len(merged) == 4
    assert len(all_dets) == 4
    nn = next(m for m in merged if m["raw_text"] == "Ngoại ngữ")
    assert nn["bbox"] == [85.8, 477.0, 179.8, 510.3]
