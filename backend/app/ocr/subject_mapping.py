from typing import Optional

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
    "ngoai ngu": "ANH",
    "ngoai ngu 1": "ANH",
    "ngoai ngu 1 (tieng anh)": "ANH",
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
    "giao duc cong dan": "KTPL",
    "gd kinh te va phap luat": "KTPL",
    "gdkt&pl": "KTPL",
    "gdktpl": "KTPL",
    "kinh te va phap luat": "KTPL",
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
}


def map_subject_name(raw_name: str) -> Optional[str]:
    norm = remove_accents(raw_name)
    if norm in _VARIANT_MAP:
        return _VARIANT_MAP[norm]
    if "tieng trung" in norm:
        return "TRUNG"
    if "ngoai ngu" in norm or "tieng anh" in norm:
        return "ANH"
    if "nong nghiep" in norm:
        return "CNNN"
    if "cong nghe" in norm:
        return "CNCN"
    if "kinh te" in norm or "phap luat" in norm or "gdcd" in norm:
        return "KTPL"
    for key, code in _VARIANT_MAP.items():
        if key in norm:
            return code
    return None
