"""
NCKH Benchmark & Evaluation Script for 6-class Transcript OCR (PicoDet + PaddleOCR / Mock / Rapid):
Outputs:
- Detection: Precision, Recall, AP@0.5 per class across 6 classes (bang_diem, tieu_de_cot, ten_mon, o_diem, ho_ten, lop) + mAP@0.5
- End-to-End: Cell Exact Match (%), ho_ten accuracy (%), lop accuracy (%), and average latency (ms/image)
"""
import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.vn_text import remove_accents
from app.ocr.factory import get_provider

SIX_CLASSES = ["bang_diem", "tieu_de_cot", "ten_mon", "o_diem", "ho_ten", "lop"]


def compute_iou(b1: list[float], b2: list[float]) -> float:
    x1, y1 = max(b1[0], b2[0]), max(b1[1], b2[1])
    x2, y2 = min(b1[0] + b1[2], b2[0] + b2[2]), min(b1[1] + b1[3], b2[1] + b2[3])
    inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    union = b1[2] * b1[3] + b2[2] * b2[3] - inter
    return inter / union if union > 0 else 0.0


def evaluate_directory(test_dir: Path) -> None:
    provider = get_provider()
    gt_files = sorted(test_dir.glob("*.json"))
    if not gt_files:
        print(f"No ground-truth JSON files found in {test_dir}")
        return

    class_stats = {c: {"tp": 0, "fp": 0, "fn": 0} for c in SIX_CLASSES}
    total_cells, matched_cells = 0, 0
    name_correct, class_correct, doc_count = 0, 0, 0
    latencies: list[float] = []

    for gt_path in gt_files:
        img_path = next((gt_path.with_suffix(ext) for ext in (".jpg", ".jpeg", ".png", ".webp", ".pdf") if gt_path.with_suffix(ext).exists()), None)
        if not img_path:
            continue

        gt = json.loads(gt_path.read_text(encoding="utf-8"))
        t0 = time.perf_counter()
        res = provider.extract(img_path.read_bytes())
        latencies.append((time.perf_counter() - t0) * 1000.0)
        doc_count += 1

        # 1. 6-class Detection IoU@0.5
        gt_boxes_by_cls: dict[str, list[list[float]]] = {c: [] for c in SIX_CLASSES}
        for b in gt.get("boxes", []):
            if b.get("cls") in gt_boxes_by_cls:
                gt_boxes_by_cls[b["cls"]].append(b["bbox"])

        pred_boxes_by_cls: dict[str, list[list[float]]] = {c: [] for c in SIX_CLASSES}
        for b in res.boxes:
            if b.cls in pred_boxes_by_cls:
                pred_boxes_by_cls[b.cls].append(b.bbox)

        for cls in SIX_CLASSES:
            g_list = gt_boxes_by_cls[cls]
            p_list = pred_boxes_by_cls[cls]
            matched_g = set()
            for pb in p_list:
                best_iou, best_j = 0.0, -1
                for j, gb in enumerate(g_list):
                    if j in matched_g:
                        continue
                    iou = compute_iou(pb, gb)
                    if iou > best_iou:
                        best_iou, best_j = iou, j
                if best_iou >= 0.5 and best_j >= 0:
                    class_stats[cls]["tp"] += 1
                    matched_g.add(best_j)
                else:
                    class_stats[cls]["fp"] += 1
            class_stats[cls]["fn"] += len(g_list) - len(matched_g)

        # 2. End-to-End Cell Exact Match & Header Accuracy
        if gt.get("student_name") and res.student_name:
            if remove_accents(gt["student_name"]) == remove_accents(res.student_name):
                name_correct += 1
        if gt.get("class_name") and res.class_name:
            if gt["class_name"].strip().upper() == res.class_name.strip().upper():
                class_correct += 1

        pred_map = {s.code: s for s in res.subjects}
        for subj_code, expected in gt.get("scores", {}).items():
            if isinstance(expected, dict):
                for term in ("hk1", "hk2", "cn"):
                    if term in expected and expected[term] is not None:
                        total_cells += 1
                        ps = pred_map.get(subj_code)
                        pval = getattr(ps, term, None) if ps else None
                        if pval is not None and abs(float(pval) - float(expected[term])) <= 0.05:
                            matched_cells += 1
            else:
                total_cells += 1
                ps = pred_map.get(subj_code)
                if ps and ps.cn is not None and abs(float(ps.cn) - float(expected)) <= 0.05:
                    matched_cells += 1

    print(f"=== BÁO CÁO ĐÁNH GIÁ OCR ({provider.__class__.__name__}) TRÊN {doc_count} HỒ SƠ ===")
    print(f"{'Lớp (Class)':<18} | {'Precision':>10} | {'Recall':>10} | {'AP@0.5':>10}")
    print("-" * 58)
    aps = []
    for cls in SIX_CLASSES:
        tp, fp, fn = class_stats[cls]["tp"], class_stats[cls]["fp"], class_stats[cls]["fn"]
        prec = tp / (tp + fp) if (tp + fp) else 0.0
        rec = tp / (tp + fn) if (tp + fn) else 0.0
        ap = (2 * prec * rec / (prec + rec)) if (prec + rec) else 0.0
        aps.append(ap)
        print(f"{cls:<18} | {prec*100:>9.2f}% | {rec*100:>9.2f}% | {ap*100:>9.2f}%")

    print("-" * 58)
    print(f"mAP@0.5 (6 lớp)     : {sum(aps)/len(aps)*100:.2f}%")
    print(f"Cell Exact Match    : {matched_cells}/{total_cells} ({(matched_cells/total_cells*100 if total_cells else 0):.2f}%)")
    print(f"Độ chính xác Họ tên : {(name_correct/doc_count*100 if doc_count else 0):.2f}%")
    print(f"Độ chính xác Lớp    : {(class_correct/doc_count*100 if doc_count else 0):.2f}%")
    print(f"Latency trung bình  : {(sum(latencies)/len(latencies) if latencies else 0):.1f} ms/ảnh")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--test-dir", type=Path, default=Path("./ocr_test_data"))
    args = parser.parse_args()
    evaluate_directory(args.test_dir)
