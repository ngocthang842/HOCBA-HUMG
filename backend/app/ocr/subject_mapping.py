import re
import unicodedata
from typing import Optional, Tuple

from rapidfuzz import fuzz

from app.core.vn_text import remove_accents

SUBJECT_DISPLAY_NAMES: dict[str, str] = {
    "TOAN": "Toán",
    "VAN": "Ngữ văn",
    "ANH": "Tiếng Anh",
    "LY": "Vật lí",
    "HOA": "Hóa học",
    "SINH": "Sinh học",
    "SU": "Lịch sử",
    "DIA": "Địa lí",
    "KTPL": "Giáo dục kinh tế và pháp luật (GDCD)",
    "TIN": "Tin học",
    "CNCN": "Công nghệ công nghiệp",
    "CNNN": "Công nghệ nông nghiệp",
    "TRUNG": "Tiếng Trung",
}

SUBJECT_ORDER: list[str] = [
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
]

_VARIANT_MAP: dict[str, str] = {
    "toan": "TOAN",
    "toan hoc": "TOAN",
    "ngu van": "VAN",
    "van": "VAN",
    "tieng anh": "ANH",
    "anh van": "ANH",
    "ngoai ngu": "ANH",
    "ngoai ngu 1": "ANH",
    "ngoai ngu anh": "ANH",
    "ngoai ngu tieng anh": "ANH",
    "ngoai ngu 1 (tieng anh)": "ANH",
    "ngoai ngu 1 tieng anh": "ANH",
    "vat ly": "LY",
    "vat li": "LY",
    "hoa hoc": "HOA",
    "hoa": "HOA",
    "sinh hoc": "SINH",
    "sinh": "SINH",
    "lich su": "SU",
    "su": "SU",
    "dia ly": "DIA",
    "dia li": "DIA",
    "dia": "DIA",
    "gdcd": "KTPL",
    "ktpl": "KTPL",
    "giao duc cong dan": "KTPL",
    "gd kinh te va phap luat": "KTPL",
    "gdkt&pl": "KTPL",
    "gdkt pl": "KTPL",
    "gdktpl": "KTPL",
    "kinh te va phap luat": "KTPL",
    "giao duc kinh te pháp luat": "KTPL",
    "giao duc kinh te phap luat": "KTPL",
    "giao duc kinh te va phap luat": "KTPL",
    "tin hoc": "TIN",
    "tin": "TIN",
    "cong nghe": "CNCN",
    "cong nghe cong nghiep": "CNCN",
    "cong nghe thiet ke": "CNCN",
    "cong nghe nong nghiep": "CNNN",
    "tieng trung": "TRUNG",
    "tieng trung quoc": "TRUNG",
    "ngoai ngu 1 (tieng trung)": "TRUNG",
    "ngoai ngu 1 tieng trung": "TRUNG",
}

# Full canonical dictionary (including non-admission subjects so RapidFuzz never mis-maps e.g. Tiếng Nhật -> Tiếng Anh)
_FULL_CANONICAL_SUBJECTS: list[tuple[str, Optional[str]]] = [
    ("Toán", "TOAN"),
    ("Toán học", "TOAN"),
    ("Ngữ văn", "VAN"),
    ("Tiếng Anh", "ANH"),
    ("Anh văn", "ANH"),
    ("Ngoại ngữ 1", "ANH"),
    ("Ngoại ngữ 1 (Tiếng Anh)", "ANH"),
    ("Ngoại ngữ Tiếng Anh", "ANH"),
    ("Vật lí", "LY"),
    ("Hóa học", "HOA"),
    ("Sinh học", "SINH"),
    ("Lịch sử", "SU"),
    ("Địa lí", "DIA"),
    ("Giáo dục công dân", "KTPL"),
    ("Giáo dục kinh tế và pháp luật", "KTPL"),
    ("Tin học", "TIN"),
    ("Công nghệ", "CNCN"),
    ("Công nghệ công nghiệp", "CNCN"),
    ("Công nghệ nông nghiệp", "CNNN"),
    ("Tiếng Trung", "TRUNG"),
    ("Ngoại ngữ 1 (Tiếng Trung)", "TRUNG"),
    # Non-admission / pass-fail / summary subjects
    ("Giáo dục thể chất", None),
    ("Thể dục", None),
    ("Giáo dục quốc phòng và an ninh", None),
    ("Hoạt động trải nghiệm, hướng nghiệp", None),
    ("Nội dung giáo dục của địa phương", None),
    ("Âm nhạc", None),
    ("Mĩ thuật", None),
    ("Nghề phổ thông", None),
    ("Tự chọn", None),
    ("Tiếng Pháp", None),
    ("Tiếng Nhật", None),
    ("Tiếng Đức", None),
    ("Tiếng Nga", None),
    ("Tiếng Hàn", None),
    ("Ngoại ngữ 2", None),
    ("Tiếng dân tộc thiểu số", None),
    ("ĐTB các môn học", None),
]

_DOUBLE_CONSONANT_RE = re.compile(r"([bcdfghklmnpqrstvxzđBCDFGHKLMNPQRSTVXZĐ])\1+", flags=re.UNICODE)
_VOWEL_BASES = {"a", "e", "i", "o", "u", "y"}


def collapse_vietnamese_stutter(text: str) -> str:
    """
    Hậu xử lý lỗi lặp ký tự CTC trên font tiếng Việt:
    - Gộp phụ âm đôi bất hợp lệ trong tiếng Việt ('Đinh Vănn Anh' -> 'Đinh Văn Anh')
    - Gộp nguyên âm đôi trùng gốc bị chồng dấu ('YỄẾN' -> 'YẾN', 'Tiềên' -> 'Tiền', 'Ngoạii' -> 'Ngoại')
    """
    if not text:
        return ""
    s = unicodedata.normalize("NFC", text).strip()
    s = re.sub(r"\s+", " ", s)
    s = _DOUBLE_CONSONANT_RE.sub(r"\1", s)

    out: list[str] = []
    for ch in s:
        if out:
            prev = out[-1]
            b_prev = remove_accents(prev).strip()
            b_curr = remove_accents(ch).strip()
            if (
                len(b_prev) == 1
                and b_prev == b_curr
                and b_curr in _VOWEL_BASES
                and (prev.lower() != b_prev or ch.lower() != b_curr or b_curr in ("i", "e", "y"))
            ):
                # Giữ ký tự có dấu rõ hơn (ưu tiên ký tự sau nếu cả hai cùng có dấu như 'ỄẾ' -> 'Ế', 'ềê' -> 'ề')
                prev_accented = prev.lower() != b_prev
                curr_accented = ch.lower() != b_curr
                if curr_accented and not prev_accented:
                    out[-1] = ch
                elif curr_accented and prev_accented:
                    # Ví dụ 'ỄẾ' -> giữ nguyên hoa/thường của prev với dấu của ch nếu ch có dấu thanh
                    out[-1] = ch.upper() if prev.isupper() else ch
                continue
        out.append(ch)
    return "".join(out)


def _norm_key(raw: str) -> str:
    base = remove_accents(raw or "")
    base = re.sub(r"[^a-z0-9\s]", " ", base)
    return re.sub(r"\s+", " ", base).strip()


def canonicalize_subject_text(raw_name: str, is_pass_fail: bool = False) -> Tuple[str, Optional[str]]:
    """
    Chuẩn hóa hậu xử lý tên môn học (kiểu HocBa Studio):
    Sửa các lỗi gãy chữ / chồng dòng 2 dòng của OCR (ví dụ: 'giáo dục c kin tế',
    'Giáo dục nc kin ị ậố', 'Ngoại ngữ 1Tiếng Anh)', 'Hoại trải nghimông ghiệp')
    về đúng tên môn chuẩn tiếng Việt và mã môn xét tuyển (hoặc None nếu không thuộc 13 môn xét tuyển).
    """
    cleaned = collapse_vietnamese_stutter(raw_name or "")
    if not cleaned:
        return "", None

    norm = _norm_key(cleaned)
    if not norm:
        return cleaned, None

    # 1. Dòng tổng kết ĐTB các môn học
    if (
        "dtb" in norm
        or "trung binh" in norm
        or norm in ("ca n hoc", "cac mon hoc", "tb cac mon", "dtb cac mon hoc")
        or ("mon hoc" in norm and ("dtb" in norm or norm.startswith("ca ")))
    ):
        return "ĐTB các môn học", None

    # 2. Ngoại ngữ 2 & các ngoại ngữ không nằm trong tổ hợp xét tuyển MDA (Pháp, Nhật, Đức, Nga, Hàn, Dân tộc)
    # Bắt buộc kiểm tra TRƯỚC Tiếng Anh / Ngoại ngữ để không bị khớp nhầm 'Tiếng Nhật' -> 'Tiếng Anh'
    if "ngoai ngu 2" in norm or "goai ngu 2" in norm or norm in ("nn2", "nn 2"):
        if "phap" in norm:
            return "Ngoại ngữ 2 (Tiếng Pháp)", None
        if "trung" in norm:
            return "Ngoại ngữ 2 (Tiếng Trung)", None
        if "nhat" in norm:
            return "Ngoại ngữ 2 (Tiếng Nhật)", None
        if "duc" in norm:
            return "Ngoại ngữ 2 (Tiếng Đức)", None
        return "Ngoại ngữ 2", None

    if "chn ngoai ngu" in norm or "chon ngoai ngu" in norm:
        return "Tự chọn Ngoại ngữ", None
    if "tieng nhat" in norm or "nhat ban" in norm:
        return "Tiếng Nhật", None
    if "tieng duc" in norm:
        return "Tiếng Đức", None
    if "tieng phap" in norm:
        return "Tiếng Pháp", None
    if "tieng nga" in norm:
        return "Tiếng Nga", None
    if "tieng han" in norm:
        return "Tiếng Hàn", None
    if "dan toc" in norm or "thieu so" in norm:
        return "Tiếng dân tộc thiểu số", None

    # 3. Các môn bắt buộc/đặc thù không tính tổ hợp 13 môn (GDĐP, HĐTN-HN, GDQP-AN, GDTC, Âm nhạc, Mĩ thuật, Nghề)
    if (
        norm in ("gddp", "gdp", "ndgddp", "noi dung gdp", "noi dung gddp")
        or "dia phuong" in norm
        or "diaphuong" in norm
        or "noi dung" in norm
        or norm.startswith("i dung")
    ):
        return "Nội dung giáo dục của địa phương", None

    if (
        norm in ("hdtn", "tnhn", "hdtnhn", "hdtn hn")
        or (
            any(
                k in norm
                for k in (
                    "trai ngh",
                    "tirai ng",
                    "nghiem",
                    "ngtiem",
                    "huong nghiep",
                    "nghuiep",
                    "ghirai",
                    "hoat dong",
                    "ai nghiep",
                )
            )
            and "cong nghiep" not in norm
            and "nong nghiep" not in norm
        )
        or (
            is_pass_fail
            and any(k in norm for k in ("ha gh", "haoong", "haghe", "hoa e", "hoai ", "oai ", "ng niep"))
        )
    ):
        return "Hoạt động trải nghiệm, hướng nghiệp", None

    if any(
        k in norm
        for k in (
            "gdqp",
            "qpan",
            "gqp",
            "quoc ph",
            "uoc ph",
            "uo ph",
            "an ninh",
            "an inh",
            "nug phon",
        )
    ):
        return "Giáo dục quốc phòng và an ninh", None

    if "the duc" in norm:
        return "Thể dục", None
    if (
        norm == "gdtc"
        or any(k in norm for k in ("the chat", "the cht", "cuc cht", "to chat", "hechat", "he chat"))
        or (is_pass_fail and "giao" in norm and ("chat" in norm or "cht" in norm))
    ):
        return "Giáo dục thể chất", None

    if "am nhac" in norm:
        return "Âm nhạc", None
    if "mi thuat" in norm or "my thuat" in norm:
        return "Mĩ thuật", None
    if "nghe" in norm and "cong nghe" not in norm:
        return "Nghề phổ thông", None
    if "tu chon" in norm:
        return "Tự chọn", None

    # 4. Nhóm 13 môn xét tuyển đại học HUMG (MDA)
    if "tieng trung" in norm or "trung quoc" in norm or "hoa van" in norm:
        return "Tiếng Trung", "TRUNG"

    if any(
        k in norm
        for k in (
            "tieng anh",
            "ieng anh",
            "anh van",
            "ngoai ngu",
            "goai ngu",
            "ngoai nu",
            "ngai ngu",
            "nga ngu",
        )
    ):
        if any(k in norm for k in ("ngoai ngu", "goai ngu", "ngoai nu", "ngai ngu", "nga ngu")):
            if "anh" in norm or "angnh" in norm:
                return "Ngoại ngữ 1 (Tiếng Anh)", "ANH"
            if "1" in norm:
                return "Ngoại ngữ 1", "ANH"
            return "Ngoại ngữ", "ANH"
        return "Tiếng Anh", "ANH"

    # Giáo dục kinh tế và pháp luật / GDCD (xử lý mọi biến thể lỗi font 2 dòng như 'giáo dục c kin tế', 'Giáo dục nc kin ị ậố')
    if norm == "gdcd" or "cong dan" in norm:
        return "Giáo dục công dân", "KTPL"
    if (
        any(
            k in norm
            for k in (
                "ktpl",
                "kt pl",
                "gdkt",
                "kinh te",
                "kin te",
                "nc kin",
                "dc kin",
                "gc kin",
                "c kin",
                "phap luat",
                "p luat",
                "p uat",
            )
        )
        or (
            "giao" in norm
            and any(tok in norm for tok in ("duc", "du", "kt", "pl", "kin", "luat", "tdu"))
            and not is_pass_fail
            and len(norm) >= 8
            and not any(
                excl in norm
                for excl in ("quoc", "phong", "phon", "an ninh", "ninh", "the chat", "the duc", "dia phuong", "cong dan")
            )
        )
    ):
        return "Giáo dục kinh tế và pháp luật", "KTPL"

    if "nong nghiep" in norm:
        return "Công nghệ nông nghiệp", "CNNN"
    if "cong nghe" in norm:
        if "cong nghiep" in norm:
            return "Công nghệ công nghiệp", "CNCN"
        return "Công nghệ", "CNCN"

    if "toan" in norm:
        return ("Toán học" if "hoc" in norm else "Toán"), "TOAN"
    if "ngu van" in norm or norm == "van":
        return "Ngữ văn", "VAN"
    if "vat li" in norm or "vat ly" in norm or norm in ("ly", "li"):
        return "Vật lí", "LY"
    if "hoa hoc" in norm or norm == "hoa":
        return "Hóa học", "HOA"
    if "sinh hoc" in norm or norm == "sinh":
        return "Sinh học", "SINH"
    if "lich su" in norm or norm == "su":
        return "Lịch sử", "SU"
    if "dia li" in norm or "dia ly" in norm or norm == "dia":
        return "Địa lí", "DIA"
    if "tin hoc" in norm or norm == "tin":
        return "Tin học", "TIN"

    # 5. Tra thẳng bảng _VARIANT_MAP hoặc so khớp mờ có kiểm soát trên từ điển đầy đủ
    if norm in _VARIANT_MAP:
        code = _VARIANT_MAP[norm]
        return SUBJECT_DISPLAY_NAMES[code], code

    best_score = 0.0
    best_pair: Tuple[str, Optional[str]] = (cleaned, None)
    for canon_label, canon_code in _FULL_CANONICAL_SUBJECTS:
        c_norm = _norm_key(canon_label)
        if len(norm) < 3 or len(c_norm) < 3:
            continue
        ratio = fuzz.ratio(norm, c_norm)
        if ratio > best_score:
            best_score = ratio
            best_pair = (canon_label, canon_code)

    if best_score >= 78.0:
        return best_pair
    return cleaned, None


def map_subject_name(raw_name: str) -> Optional[str]:
    """Ánh xạ tên môn thô từ OCR sang mã môn chuẩn trong 13 môn xét tuyển."""
    _, code = canonicalize_subject_text(raw_name, is_pass_fail=False)
    return code


_NON_NAME_KEYWORDS = (
    "huyen ",
    "tinh ",
    "thanh pho",
    "truong ",
    "thpt ",
    "so gd",
    "quan ",
    "xa ",
    "phuong ",
    "nam hoc",
)


def is_plausible_student_name(raw_name: str) -> bool:
    norm = _norm_key(raw_name)
    if not norm or len(norm) < 3:
        return False
    if any(ch.isdigit() for ch in norm):
        return False
    for kw in _NON_NAME_KEYWORDS:
        if norm.startswith(kw) or f" {kw}" in norm:
            return False
    return True


def clean_student_name(raw_name: str) -> str:
    """Làm sạch họ tên học sinh: bỏ tiền tố 'Họ và tên:', gộp ký tự lặp CTC và chuẩn hóa khoảng trắng."""
    if not raw_name:
        return ""
    s = unicodedata.normalize("NFC", raw_name).strip()
    s = re.sub(
        r"^(?:họ\s*và\s*tên(?:\s*học\s*sinh)?|họ\s*tên(?:\s*học\s*sinh)?|học\s*sinh)\s*[:.\-]?\s*",
        "",
        s,
        flags=re.IGNORECASE,
    )
    s = re.sub(r"^[:.\-\s]+|[:.\-\s]+$", "", s)
    s = collapse_vietnamese_stutter(s)
    return s


def clean_class_name(raw_class: str, hint_grade: Optional[int] = None) -> Tuple[str, Optional[int]]:
    """
    Làm sạch tên lớp & trích xuất khối lớp (10 | 11 | 12):
    - Bỏ tiền tố 'Lớp:', 'Li12B' -> '12B'
    - Sửa nhầm lẫn ký tự '1OA1' -> '10A1', '1lA2' -> '11A2'
    - Sửa vạch kẻ dọc bị nhận nhầm thành số 1 sau khối lớp: '121A14' -> '12A14'
    """
    if not raw_class:
        return "", hint_grade
    s = unicodedata.normalize("NFC", raw_class).strip()
    s = re.sub(r"^(?:lớp|lơp|lop|khối|khoi)\s*[:.\-]?\s*", "", s, flags=re.IGNORECASE)
    s = re.sub(r"^[lLiI|]+\s*(?=1[012OolI])", "", s)
    s = re.sub(r"\s+", "", s).upper()
    s = re.sub(r"^[:.\-]+|[:.\-]+$", "", s)

    # Sửa lỗi OCR đầu chuỗi khối lớp
    if s.startswith("1O"):
        s = "10" + s[2:]
    elif s.startswith(("1L", "1I")):
        s = "11" + s[2:]

    # Sửa lỗi vạch dọc bảng bị đọc thành chữ số '1' ngay sau 10/11/12 trước chữ cái lớp (VD: '121A14' -> '12A14')
    s = re.sub(r"^(10|11|12)[1I|]([A-Z])", r"\1\2", s)

    m = re.match(r"^(10|11|12)(?:\D|$)", s)
    grade = int(m.group(1)) if m else None
    if grade is None:
        m_any = re.search(r"(10|11|12)", s)
        if m_any:
            grade = int(m_any.group(1))
    return s, grade


def parse_hocba_score(raw_text: str) -> Tuple[str, Optional[float], bool]:
    """
    Chuẩn hóa điểm học bạ:
    Trả về (display_text, numeric_value, is_pass_fail).
    - '8,5' -> ('8.5', 8.5, False)
    - '86'  -> ('8.6', 8.6, False)
    - '100' -> ('10.0', 10.0, False)
    - 'Đ' / 'Đạt' / 'Đạ' -> ('Đ', None, True)
    - 'CĐ' / 'Chưa đạt' -> ('CĐ', None, True)
    """
    t = unicodedata.normalize("NFC", raw_text or "").strip().replace(",", ".")
    t = re.sub(r"\s+", "", t)
    if not t:
        return "", None, False

    tu = remove_accents(t).upper()
    if t.upper() in ("Đ", "ĐẠT", "ĐẠ") or tu in ("D", "DAT", "DA"):
        return "Đ", None, True
    if t.upper().startswith("CĐ") or tu.startswith(("CD", "CHUADAT")):
        return "CĐ", None, True

    t_num = re.sub(r"[^0-9.]", "", t)
    if not t_num:
        return t, None, False

    if re.fullmatch(r"\d{2}", t_num) and t_num != "10":
        val = int(t_num) / 10.0
        return f"{val:.1f}", round(val, 2), False
    if t_num == "100":
        return "10.0", 10.0, False

    try:
        val = float(t_num)
        if 0.0 <= val <= 10.0:
            return f"{val:.1f}", round(val, 2), False
        if 10.0 < val < 100.0:
            v2 = round(val / 10.0, 2)
            if 0.0 <= v2 <= 10.0:
                return f"{v2:.1f}", v2, False
    except ValueError:
        pass
    return t, None, False
