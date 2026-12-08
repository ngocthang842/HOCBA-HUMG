import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.chat.extra_intent_roots import EXTRA_INTENT_ROOTS
from app.core.config import ROOT_DIR
from app.core.vn_text import remove_accents

FILLERS_PREFIX = ["", "cho em hỏi ", "ad ơi ", "cho mình hỏi ", "bạn ơi ", "thầy cô cho em hỏi "]
FILLERS_SUFFIX = ["", " ạ", " nhé", " với ạ", " được không ạ", "?"]

ABBREV_REPLACEMENTS = [
    ("học bạ", "hb"),
    ("nguyện vọng", "nv"),
    ("đăng ký", "đk"),
    ("công nghệ thông tin", "cntt"),
    ("khu vực", "kv"),
    ("không", "ko"),
    ("như thế nào", "ntn"),
    ("hồ sơ", "hs"),
]


def augment_dataset() -> list[dict]:
    faq_path = ROOT_DIR / "seed" / "faq_seed.json"
    majors_path = ROOT_DIR / "seed" / "majors_2026.json"
    combos_path = ROOT_DIR / "seed" / "combinations.json"

    faq = json.loads(faq_path.read_text(encoding="utf-8"))["items"]
    majors = json.loads(majors_path.read_text(encoding="utf-8"))["majors"]
    combos = list(json.loads(combos_path.read_text(encoding="utf-8"))["combinations"].keys())

    rng = random.Random(42)
    rows: list[dict] = []
    group_counter = 0

    # Group base questions by intent and merge EXTRA_INTENT_ROOTS so each intent has >= 25 distinct root questions
    intent_roots: dict[str, list[str]] = {}
    for item in faq:
        intent = item["intent"]
        intent_roots.setdefault(intent, [])
        for q in item.get("questions", []):
            if q not in intent_roots[intent]:
                intent_roots[intent].append(q)
    for intent, extras in EXTRA_INTENT_ROOTS.items():
        intent_roots.setdefault(intent, [])
        for q in extras:
            if q not in intent_roots[intent]:
                intent_roots[intent].append(q)

    for intent, base_questions in intent_roots.items():
        for base_q in base_questions:
            group_counter += 1
            variants: set[str] = {base_q}

            for _ in range(8):
                pre = rng.choice(FILLERS_PREFIX)
                suf = rng.choice(FILLERS_SUFFIX)
                cand = f"{pre}{base_q}{suf}".strip()
                if rng.random() < 0.4:
                    for src, dst in ABBREV_REPLACEMENTS:
                        if src in cand.lower():
                            cand = cand.lower().replace(src, dst)
                variants.add(cand)
                if rng.random() < 0.5:
                    variants.add(remove_accents(cand))

            for v in list(variants)[:9]:
                rows.append({"text": v, "intent": intent, "group_id": group_counter})

    out_dir = ROOT_DIR / "backend" / "models_artifacts"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / "faq_augmented.json"
    out_file.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Generated {len(rows)} augmented samples across {len({r['intent'] for r in rows})} intents -> {out_file}")
    return rows


if __name__ == "__main__":
    augment_dataset()
