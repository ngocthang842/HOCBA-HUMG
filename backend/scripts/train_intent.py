import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
from PIL import Image, ImageDraw
from sklearn.metrics import confusion_matrix, f1_score
from sklearn.model_selection import GroupKFold

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.chat.intent_classifier import DEFAULT_MODEL_PATH, MODEL_DIR, build_pipeline
from app.chat.normalizer import normalize_query
from app.core.config import ROOT_DIR


def render_confusion_matrix_png(cm: np.ndarray, labels: list[str], out_path: Path) -> None:
    cell = 22
    margin = 160
    n = len(labels)
    size = margin + n * cell + 20
    img = Image.new("RGB", (size, size), (255, 255, 255))
    draw = ImageDraw.Draw(img)
    max_val = max(1, int(cm.max()))

    for i in range(n):
        draw.text((6, margin + i * cell + 4), labels[i][:20], fill=(20, 20, 20))
        for j in range(n):
            v = int(cm[i, j])
            intensity = int(255 - (v / max_val) * 200)
            color = (intensity, intensity, 255) if i == j else (255, intensity, intensity)
            x0, y0 = margin + j * cell, margin + i * cell
            draw.rectangle([x0, y0, x0 + cell - 2, y0 + cell - 2], fill=color, outline=(220, 220, 220))
            if v > 0:
                draw.text((x0 + 4, y0 + 4), str(v), fill=(0, 0, 0))

    img.save(out_path)


def train_and_evaluate(extra_samples: list[dict] | None = None) -> dict:
    aug_file = MODEL_DIR / "faq_augmented.json"
    if not aug_file.exists():
        from scripts.augment_faq import augment_dataset

        rows = augment_dataset()
    else:
        rows = json.loads(aug_file.read_text(encoding="utf-8"))

    if extra_samples:
        max_gid = max((r["group_id"] for r in rows), default=1)
        for idx, s in enumerate(extra_samples, start=1):
            rows.append({"text": s["text"], "intent": s["intent"], "group_id": max_gid + idx})

    texts = np.array([normalize_query(r["text"])[1] for r in rows])
    labels = np.array([r["intent"] for r in rows])
    groups = np.array([r["group_id"] for r in rows])

    n_splits = min(5, len(set(groups)))
    gkf = GroupKFold(n_splits=n_splits)
    y_true_all, y_pred_all = [], []

    for train_idx, val_idx in gkf.split(texts, labels, groups):
        pipe = build_pipeline()
        pipe.fit(texts[train_idx], labels[train_idx])
        preds = pipe.predict(texts[val_idx])
        y_true_all.extend(labels[val_idx])
        y_pred_all.extend(preds)

    macro_f1 = float(f1_score(y_true_all, y_pred_all, average="macro"))
    unique_labels = sorted(set(labels))
    cm = confusion_matrix(y_true_all, y_pred_all, labels=unique_labels)

    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    cm_path = MODEL_DIR / "confusion_matrix.png"
    render_confusion_matrix_png(cm, unique_labels, cm_path)

    full_pipe = build_pipeline()
    full_pipe.fit(texts, labels)
    version = f"v{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}"
    joblib.dump({"pipeline": full_pipe, "version": version, "macro_f1": macro_f1}, DEFAULT_MODEL_PATH)

    print(f"Trained intent model {version} | samples={len(texts)} | GroupKFold macro-F1={macro_f1:.4f}")
    return {
        "version": version,
        "macro_f1": round(macro_f1, 4),
        "sample_count": len(texts),
        "model_path": str(DEFAULT_MODEL_PATH),
        "confusion_matrix_path": str(cm_path),
    }


if __name__ == "__main__":
    train_and_evaluate()
