import re
from dataclasses import dataclass, field
from typing import Optional

from rapidfuzz import fuzz

from app.core.vn_text import normalize_nfc, remove_accents

ABBREVIATIONS: dict[str, str] = {
    "hb": "hoc ba",
    "nv": "nguyen vong",
    "nv1": "nguyen vong 1",
    "dk": "dang ky",
    "đk": "dang ky",
    "cntt": "cong nghe thong tin",
    "kv": "khu vuc",
    "kv1": "khu vuc 1",
    "kv2": "khu vuc 2",
    "ko": "khong",
    "k": "khong",
    "ntn": "nhu the nao",
    "dc": "duoc",
    "đc": "duoc",
    "kt": "ky thuat",
    "qtkd": "quan tri kinh doanh",
    "tcnh": "tai chinh ngan hang",
    "khdl": "khoa hoc du lieu",
    "ttnt": "tri tue nhan tao",
    "nna": "ngon ngu anh",
    "nntq": "ngon ngu trung quoc",
    "hs": "ho so",
    "ts": "thi sinh",
    "thpt": "trung hoc pho thong",
    "cccd": "can cuoc cong dan",
    "sdt": "so dien thoai",
    "mda": "mo dia chat",
    "humg": "mo dia chat",
}


@dataclass
class ExtractedEntities:
    major_codes: list[str] = field(default_factory=list)
    major_names: list[str] = field(default_factory=list)
    combo_codes: list[str] = field(default_factory=list)
    profile_codes: list[str] = field(default_factory=list)
    cccds: list[str] = field(default_factory=list)
    normalized_text: str = ""
    expanded_unaccent: str = ""


def expand_abbreviations(text_unaccent: str) -> str:
    tokens = re.findall(r"\w+|[^\w\s]", text_unaccent)
    out = []
    for tok in tokens:
        out.append(ABBREVIATIONS.get(tok, tok))
    return " ".join(out)


def normalize_query(text: str) -> tuple[str, str]:
    nfc = normalize_nfc(text)
    unaccent = remove_accents(nfc)
    expanded = expand_abbreviations(unaccent)
    return nfc, expanded


def extract_entities(
    text: str,
    majors_catalog: Optional[list[tuple[str, str]]] = None,
) -> ExtractedEntities:
    nfc, expanded = normalize_query(text)
    major_codes = re.findall(r"\b\d{7}(?:TL)?\b", nfc, flags=re.IGNORECASE)
    major_codes = [m.upper() for m in major_codes]

    combo_codes = re.findall(r"\b[A-DX]\d{2}\b", nfc, flags=re.IGNORECASE)
    combo_codes = [c.upper() for c in combo_codes]

    profile_codes = re.findall(r"\bMDA\d{2}-\d{6}\b", nfc, flags=re.IGNORECASE)
    profile_codes = [p.upper() for p in profile_codes]

    cccds = re.findall(r"\b\d{12}\b", nfc)

    matched_majors: list[str] = []
    if majors_catalog:
        best_score = 0.0
        best_code: Optional[str] = None
        for code, name in majors_catalog:
            name_unaccent = remove_accents(name)
            if name_unaccent in expanded:
                matched_majors.append(code)
            else:
                score = fuzz.partial_ratio(name_unaccent, expanded)
                if len(name_unaccent) >= 8 and score >= 82 and score > best_score:
                    best_score = score
                    best_code = code
        if best_code and best_code not in matched_majors:
            matched_majors.append(best_code)

    return ExtractedEntities(
        major_codes=list(dict.fromkeys(major_codes)),
        major_names=matched_majors,
        combo_codes=list(dict.fromkeys(combo_codes)),
        profile_codes=list(dict.fromkeys(profile_codes)),
        cccds=list(dict.fromkeys(cccds)),
        normalized_text=nfc,
        expanded_unaccent=expanded,
    )
