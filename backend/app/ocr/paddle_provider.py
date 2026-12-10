import math
import os
import re
import site
import sys
import threading
import time
import unicodedata
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np
import yaml

from app.core.config import ROOT_DIR, settings
from app.core.vn_text import remove_accents
from app.ocr.base import Box, SubjectScore, TranscriptResult
from app.ocr.preprocess import normalize_document_to_jpeg
from app.ocr.subject_mapping import (
    canonicalize_subject_text,
    clean_class_name,
    clean_student_name,
    is_plausible_student_name,
    parse_hocba_score,
)


def _inject_windows_cuda_dlls() -> None:
    """Nạp DLL cuDNN 8 / cuBLAS 11 từ wheel nvidia-* trên Windows trước khi import paddle."""
    if os.name != "nt":
        return
    candidates: List[Path] = []
    for sp in site.getsitepackages() + [site.getusersitepackages()]:
        p = Path(sp) / "nvidia"
        if p.exists():
            candidates.extend(p.glob("*/bin"))
    venv_nvidia = Path(sys.prefix) / "Lib" / "site-packages" / "nvidia"
    if venv_nvidia.exists():
        candidates.extend(venv_nvidia.glob("*/bin"))

    added = set()
    for bin_dir in candidates:
        s = str(bin_dir.resolve())
        if s not in added and bin_dir.is_dir():
            added.add(s)
            os.environ["PATH"] = s + os.pathsep + os.environ.get("PATH", "")
            if hasattr(os, "add_dll_directory"):
                try:
                    os.add_dll_directory(s)
                except OSError:
                    pass


_inject_windows_cuda_dlls()

import paddle  # noqa: E402
from paddle import inference as paddle_infer  # noqa: E402


CANONICAL_HEADER_MAP = {
    "Học kì I": ["Học kì I", "Học kỳ I", "HKI", "HK1", "HK I", "H Kỳ I", "HKỳ I"],
    "Học kì II": ["Học kì II", "Học kỳ II", "HKII", "HK2", "HK II", "H Kỳ II", "HKỳ II"],
    "Cả năm": ["Cả năm", "CN", "Ca nam", "ĐTB cả năm"],
}


def _clean_header_text(raw_col: str) -> str:
    s = unicodedata.normalize("NFC", raw_col or "").strip()
    su = re.sub(r"[^A-Z0-9]+", " ", remove_accents(s).upper()).strip()
    tokens = su.split()
    if any(t in ("II", "2", "HKII", "HK2", "KY2", "KI2") or t.endswith("II") for t in tokens):
        return "Học kì II"
    if "CA" in tokens or "CN" in tokens or "NAM" in tokens:
        return "Cả năm"
    if any(t in ("I", "1", "HKI", "HK1", "KY1", "KI1") for t in tokens):
        return "Học kì I"
    return s


def _is_retest_column(col_text: str) -> bool:
    u = remove_accents(col_text or "").upper()
    return any(k in u for k in ("SAU KT", "KT LAI", "THI LAI", "REN LUYEN"))


def _normalize_col_slot(col_text: str, col_idx: int) -> str:
    su = re.sub(r"[^A-Z0-9]+", " ", remove_accents(col_text or "").upper()).strip()
    tokens = su.split()
    if any(t in ("II", "2", "HKII", "HK2", "KY2", "KI2") or t.endswith("II") for t in tokens):
        return "HK2"
    if "CA" in tokens or "CN" in tokens or "NAM" in tokens:
        return "CN"
    if any(t in ("I", "1", "HKI", "HK1", "KY1", "KI1") for t in tokens):
        return "HK1"
    slots = ["HK1", "HK2", "CN"]
    return slots[col_idx] if col_idx < len(slots) else f"COT_{col_idx + 1}"


def _box_iou_xyxy(a: List[float], b: List[float]) -> float:
    ix1, iy1 = max(a[0], b[0]), max(a[1], b[1])
    ix2, iy2 = min(a[2], b[2]), min(a[3], b[3])
    inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
    area_a = max(0.0, a[2] - a[0]) * max(0.0, a[3] - a[1])
    area_b = max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])
    union = area_a + area_b - inter
    return inter / union if union > 0 else 0.0


def _norm_xywh(bbox_xyxy: List[float], img_w: int, img_h: int) -> List[float]:
    x1 = max(0.0, min(float(img_w), float(bbox_xyxy[0])))
    y1 = max(0.0, min(float(img_h), float(bbox_xyxy[1])))
    x2 = max(x1, min(float(img_w), float(bbox_xyxy[2])))
    y2 = max(y1, min(float(img_h), float(bbox_xyxy[3])))
    return [
        round(x1 / float(img_w), 6),
        round(y1 / float(img_h), 6),
        round((x2 - x1) / float(img_w), 6),
        round((y2 - y1) / float(img_h), 6),
    ]


def _create_predictor(model_file: Path, params_file: Path, use_gpu: bool) -> paddle_infer.Predictor:
    if not model_file.exists() or not params_file.exists():
        raise FileNotFoundError(f"Thiếu file trọng số model: {model_file} hoặc {params_file}")
    # Đọc bytes qua Python Path.read_bytes() để tránh lỗi C++ ifstream không mở được đường dẫn tiếng Việt trên Windows
    model_bytes = model_file.read_bytes()
    params_bytes = params_file.read_bytes()
    cfg = paddle_infer.Config()
    cfg.set_model_buffer(model_bytes, len(model_bytes), params_bytes, len(params_bytes))
    if use_gpu and paddle.is_compiled_with_cuda():
        cfg.enable_use_gpu(500, 0)
        # Tránh lỗi fused_conv2d_add_act với cuDNN 8.9 trên depthwise conv của PicoDet / PPLCNetV3
        cfg.switch_ir_optim(False)
    else:
        cfg.disable_gpu()
        cpu_threads = max(1, int(os.getenv("OCR_CPU_THREADS", "2")))
        cfg.set_cpu_math_library_num_threads(cpu_threads)
        try:
            cfg.enable_mkldnn()
        except Exception:
            pass
        cfg.switch_ir_optim(True)
    cfg.enable_memory_optim()
    cfg.disable_glog_info()
    return paddle_infer.create_predictor(cfg)


class _StandalonePicoDet:
    def __init__(self, model_dir: Path, use_gpu: bool = False, score_threshold: float = 0.42):
        cfg_data = yaml.safe_load((model_dir / "infer_cfg.yml").read_text(encoding="utf-8"))
        self.labels: List[str] = cfg_data["label_list"]
        self.score_threshold = score_threshold
        self.target_w, self.target_h = 640, 640
        self.mean = np.array([0.485, 0.456, 0.406], dtype=np.float32)
        self.std = np.array([0.229, 0.224, 0.225], dtype=np.float32)
        self.predictor = _create_predictor(model_dir / "model.pdmodel", model_dir / "model.pdiparams", use_gpu)

    def detect(self, bgr: np.ndarray) -> List[Dict[str, Any]]:
        h, w = bgr.shape[:2]
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        resized = cv2.resize(rgb, (self.target_w, self.target_h), interpolation=cv2.INTER_CUBIC).astype(np.float32) / 255.0
        inp = ((resized - self.mean) / self.std).transpose(2, 0, 1)[None, ...]
        sf = np.array([[self.target_h / float(h), self.target_w / float(w)]], dtype=np.float32)

        self.predictor.get_input_handle("image").copy_from_cpu(inp)
        self.predictor.get_input_handle("scale_factor").copy_from_cpu(sf)
        self.predictor.run()

        out_names = self.predictor.get_output_names()
        boxes = self.predictor.get_output_handle(out_names[0]).copy_to_cpu()
        raw_results: List[Dict[str, Any]] = []
        if boxes.ndim == 2 and boxes.shape[1] >= 6:
            for row in boxes:
                cls_id = int(row[0])
                score = float(row[1])
                if score < self.score_threshold or cls_id < 0 or cls_id >= len(self.labels):
                    continue
                x1 = float(np.clip(row[2], 0, w))
                y1 = float(np.clip(row[3], 0, h))
                x2 = float(np.clip(row[4], 0, w))
                y2 = float(np.clip(row[5], 0, h))
                if x2 - x1 < 4 or y2 - y1 < 4:
                    continue
                raw_results.append(
                    {
                        "class_id": cls_id,
                        "class_name": self.labels[cls_id],
                        "det_conf": round(score, 4),
                        "bbox": [round(x1, 1), round(y1, 1), round(x2, 1), round(y2, 1)],
                    }
                )

        # Lọc NMS cùng lớp (IoU > 0.70) để loại bỏ box trùng đè lên nhau
        raw_results.sort(key=lambda d: d["det_conf"], reverse=True)
        kept: List[Dict[str, Any]] = []
        for cand in raw_results:
            if any(
                k["class_id"] == cand["class_id"] and _box_iou_xyxy(k["bbox"], cand["bbox"]) > 0.70
                for k in kept
            ):
                continue
            kept.append(cand)
        return kept


class _StandalonePaddleOCRRec:
    """
    Bắt buộc giữ nguyên cấu hình kiến trúc PPLCNetV3:
    - img_h = 48, img_w = 320 (KHÔNG giảm img_w < 320)
    - input BGR
    - ocr_score: use_space_char = False
    - ocr_text_vi: use_space_char = True
    """

    def __init__(
        self,
        model_dir: Path,
        dict_filename: str,
        use_space_char: bool,
        use_gpu: bool = False,
        img_w: int = 320,
    ):
        self.img_h = 48
        self.img_w = max(320, img_w)
        raw_chars = [
            line.rstrip("\r\n")
            for line in (model_dir / dict_filename).read_text(encoding="utf-8").splitlines()
            if line.rstrip("\r\n") != ""
        ]
        if use_space_char and " " not in raw_chars:
            raw_chars.append(" ")
        self.chars = ["<blank>"] + raw_chars
        self.predictor = _create_predictor(
            model_dir / "inference.pdmodel",
            model_dir / "inference.pdiparams",
            use_gpu,
        )
        self.in_name = self.predictor.get_input_names()[0]
        self.out_name = self.predictor.get_output_names()[0]

    def _preprocess(self, crop_bgr: np.ndarray) -> np.ndarray:
        h, w = crop_bgr.shape[:2]
        ratio = w / float(max(h, 1))
        resized_w = min(self.img_w, max(1, int(math.ceil(self.img_h * ratio))))
        resized = cv2.resize(crop_bgr, (resized_w, self.img_h))
        resized = resized.astype(np.float32).transpose(2, 0, 1) / 255.0
        resized = (resized - 0.5) / 0.5
        padded = np.zeros((3, self.img_h, self.img_w), dtype=np.float32)
        padded[:, :, :resized_w] = resized
        return padded

    def _ctc_decode(self, probs: np.ndarray) -> Tuple[str, float]:
        indices = probs.argmax(axis=1)
        max_probs = probs.max(axis=1)
        chars_out: List[str] = []
        confs_out: List[float] = []
        prev = 0
        for idx, p in zip(indices, max_probs):
            idx_i = int(idx)
            if idx_i != 0 and idx_i != prev and idx_i < len(self.chars):
                chars_out.append(self.chars[idx_i])
                confs_out.append(float(p))
            prev = idx_i
        text = unicodedata.normalize("NFC", "".join(chars_out).strip())
        conf = float(np.mean(confs_out)) if confs_out else 0.0
        return text, round(conf, 4)

    def recognize_batch(self, crops: List[np.ndarray], batch_size: int = 16) -> List[Tuple[str, float]]:
        if not crops:
            return []
        results: List[Tuple[str, float]] = []
        for start in range(0, len(crops), batch_size):
            batch_crops = crops[start : start + batch_size]
            batch_tensor = np.stack(
                [
                    self._preprocess(c)
                    if c.size > 0
                    else np.zeros((3, self.img_h, self.img_w), dtype=np.float32)
                    for c in batch_crops
                ],
                axis=0,
            )
            self.predictor.get_input_handle(self.in_name).copy_from_cpu(batch_tensor)
            self.predictor.run()
            preds = self.predictor.get_output_handle(self.out_name).copy_to_cpu()
            for i in range(preds.shape[0]):
                results.append(self._ctc_decode(preds[i]))
        return results


class _HocBaInferenceEngine:
    """Singleton giữ 3 model trong RAM với Lock bảo vệ Predictor khi chạy đa luồng."""

    def __init__(self, det_dir: Path, rec_root: Path, device_pref: str = "auto", det_threshold: float = 0.42):
        want_gpu = device_pref.lower() in ("gpu", "cuda", "auto")
        has_cuda = False
        if want_gpu and paddle.is_compiled_with_cuda():
            try:
                has_cuda = paddle.device.cuda.device_count() > 0
            except Exception:
                has_cuda = False
        self.use_cuda = has_cuda
        self.device_used = "GPU" if has_cuda else "CPU"
        self.lock = threading.Lock()

        self.detector = _StandalonePicoDet(det_dir, use_gpu=has_cuda, score_threshold=det_threshold)
        self.ocr_score = _StandalonePaddleOCRRec(
            rec_root / "ocr_score",
            "dict_score_15chars.txt",
            use_space_char=False,
            use_gpu=has_cuda,
        )
        self.ocr_text = _StandalonePaddleOCRRec(
            rec_root / "ocr_text_vi",
            "dict_vi_hocba.txt",
            use_space_char=True,
            use_gpu=has_cuda,
        )

    @staticmethod
    def _crop_box(
        bgr: np.ndarray,
        bbox: List[float],
        pad_x: int = 1,
        pad_y: int = 1,
        enhance_contrast: bool = False,
    ) -> np.ndarray:
        h, w = bgr.shape[:2]
        x1 = max(0, int(math.floor(bbox[0])) - pad_x)
        y1 = max(0, int(math.floor(bbox[1])) - pad_y)
        x2 = min(w, int(math.ceil(bbox[2])) + pad_x)
        y2 = min(h, int(math.ceil(bbox[3])) + pad_y)
        crop = bgr[y1:y2, x1:x2].copy()
        if enhance_contrast and crop.size > 0 and min(crop.shape[:2]) >= 8:
            lab = cv2.cvtColor(crop, cv2.COLOR_BGR2LAB)
            l_ch, a_ch, b_ch = cv2.split(lab)
            clahe = cv2.createCLAHE(clipLimit=1.8, tileGridSize=(4, 4))
            l_eq = clahe.apply(l_ch)
            crop = cv2.cvtColor(cv2.merge((l_eq, a_ch, b_ch)), cv2.COLOR_LAB2BGR)
        return crop

    def run_raw(self, bgr: np.ndarray) -> List[Dict[str, Any]]:
        with self.lock:
            dets = self.detector.detect(bgr)
            score_indices = [i for i, d in enumerate(dets) if d["class_name"] == "o_diem"]
            text_indices = [
                i
                for i, d in enumerate(dets)
                if d["class_name"] in ("ten_mon", "tieu_de_cot", "ho_ten", "lop")
            ]

            score_crops = [self._crop_box(bgr, dets[i]["bbox"], pad_x=1, pad_y=1) for i in score_indices]
            text_crops = []
            for i in text_indices:
                cname = dets[i]["class_name"]
                if cname == "lop":
                    text_crops.append(
                        self._crop_box(bgr, dets[i]["bbox"], pad_x=5, pad_y=2, enhance_contrast=True)
                    )
                elif cname == "ho_ten":
                    text_crops.append(
                        self._crop_box(bgr, dets[i]["bbox"], pad_x=9, pad_y=3, enhance_contrast=False)
                    )
                else:
                    text_crops.append(self._crop_box(bgr, dets[i]["bbox"], pad_x=1, pad_y=1))

            score_res = self.ocr_score.recognize_batch(score_crops)
            text_res = self.ocr_text.recognize_batch(text_crops)

        for idx, (txt, conf) in zip(score_indices, score_res):
            disp, num, is_pf = parse_hocba_score(txt)
            dets[idx]["raw_text"] = txt
            dets[idx]["text"] = disp
            dets[idx]["numeric_score"] = num
            dets[idx]["is_pass_fail"] = is_pf
            dets[idx]["ocr_conf"] = conf

        for idx, (txt, conf) in zip(text_indices, text_res):
            dets[idx]["raw_text"] = txt
            cls_name = dets[idx]["class_name"]
            if cls_name == "tieu_de_cot":
                dets[idx]["text"] = _clean_header_text(txt)
            elif cls_name == "ho_ten":
                dets[idx]["text"] = clean_student_name(txt)
            elif cls_name == "lop":
                c_name, c_grade = clean_class_name(txt)
                dets[idx]["text"] = c_name or txt.strip()
                dets[idx]["parsed_grade"] = c_grade
            else:
                dets[idx]["text"] = txt.strip()
            dets[idx]["ocr_conf"] = conf

        return dets


_ENGINE_SINGLETON: Optional[_HocBaInferenceEngine] = None
_ENGINE_INIT_LOCK = threading.Lock()


def _resolve_model_dirs() -> Tuple[Path, Path]:
    backend_dir = Path(__file__).resolve().parents[2]
    package_fallback = ROOT_DIR.parent / "HocBa_NhanDien_Package" / "HocBa_NhanDien_Package" / "models"

    def _try_det(raw: str) -> Optional[Path]:
        if not raw:
            return None
        for cand in (Path(raw), backend_dir / raw, ROOT_DIR / raw):
            if (cand / "model.pdmodel").exists():
                return cand.resolve()
        return None

    def _try_rec(raw: str) -> Optional[Path]:
        if not raw:
            return None
        for cand in (Path(raw), backend_dir / raw, ROOT_DIR / raw):
            if (cand / "ocr_score" / "inference.pdmodel").exists() and (
                cand / "ocr_text_vi" / "inference.pdmodel"
            ).exists():
                return cand.resolve()
        return None

    det_dir = (
        _try_det(settings.OCR_DET_MODEL_DIR)
        or _try_det(str(backend_dir / "models" / "picodet_6cls"))
        or _try_det(str(package_fallback / "picodet_6cls"))
    )
    rec_root = (
        _try_rec(settings.OCR_REC_MODEL_DIR)
        or _try_rec(str(backend_dir / "models"))
        or _try_rec(str(package_fallback))
    )
    if not det_dir or not rec_root:
        raise RuntimeError(
            "Không tìm thấy trọng số model picodet_6cls / ocr_score / ocr_text_vi trong backend/models."
        )
    return det_dir, rec_root


def _get_engine() -> _HocBaInferenceEngine:
    global _ENGINE_SINGLETON
    if _ENGINE_SINGLETON is not None:
        return _ENGINE_SINGLETON
    with _ENGINE_INIT_LOCK:
        if _ENGINE_SINGLETON is None:
            det_dir, rec_root = _resolve_model_dirs()
            _ENGINE_SINGLETON = _HocBaInferenceEngine(
                det_dir=det_dir,
                rec_root=rec_root,
                device_pref=settings.OCR_DEVICE or "auto",
            )
    return _ENGINE_SINGLETON


def _cluster_3_columns_from_scores(diems: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Fallback phân cụm 1D tọa độ X cho 3 cột điểm (HK1, HK2, CN) khi tiêu đề cột bị khuất."""
    xs = sorted(float(0.5 * (d["bbox"][0] + d["bbox"][2])) for d in diems)
    if len(xs) < 3:
        return []
    span = xs[-1] - xs[0]
    if span < 30:
        return []
    centers = [xs[0] + span * 0.1, xs[0] + span * 0.5, xs[0] + span * 0.9]
    for _ in range(10):
        buckets: List[List[float]] = [[], [], []]
        for x in xs:
            bi = min(range(3), key=lambda i: abs(x - centers[i]))
            buckets[bi].append(x)
        for i in range(3):
            if buckets[i]:
                centers[i] = float(np.median(buckets[i]))
    centers.sort()
    slots = ["HK1", "HK2", "CN"]
    return [{"slot": slots[i], "cx": centers[i], "cy": 0.0} for i in range(3)]


def _merge_same_cell_subject_boxes(
    mons: List[Dict[str, Any]],
    all_dets: List[Dict[str, Any]],
) -> Tuple[List[Dict[str, Any]], float]:
    """
    Gộp các box ten_mon bị tách đôi / chồng lấn trong cùng 1 ô bảng (ví dụ ô 2 dòng 'Ngoại ngữ' + '...............')
    khi IoU 2D < 0.70 làm lọt qua NMS cơ bản:
    - Luôn giữ text & confidence của box rõ nhất (det_conf * ocr_conf cao nhất).
    - Hợp nhất bbox [min_x1, min_y1, max_x2, max_y2] để tâm dọc cy nằm chính giữa ô, gióng thẳng với các ô điểm.
    - Loại bỏ box phụ khỏi all_dets để giao diện Cán bộ không bị vẽ 2 khung đè nhau và box nhiễu không cướp mất điểm.
    """
    if not mons:
        return [], 48.0

    strong_cys = sorted(
        0.5 * (m["bbox"][1] + m["bbox"][3])
        for m in mons
        if float(m["det_conf"]) * float(m.get("ocr_conf", 1.0)) >= 0.50
    )
    src_cys = strong_cys if len(strong_cys) >= 4 else sorted(0.5 * (m["bbox"][1] + m["bbox"][3]) for m in mons)
    valid_gaps = [
        src_cys[i + 1] - src_cys[i]
        for i in range(len(src_cys) - 1)
        if src_cys[i + 1] - src_cys[i] > 18.0
    ]
    median_row_gap = float(np.median(valid_gaps)) if valid_gaps else 48.0

    ranked = sorted(
        mons,
        key=lambda d: float(d["det_conf"]) * float(d.get("ocr_conf", 1.0)),
        reverse=True,
    )

    merged: List[Dict[str, Any]] = []
    absorbed_ids: set[int] = set()

    for cand in ranked:
        cb = cand["bbox"]
        cw = max(1.0, cb[2] - cb[0])
        ch = max(1.0, cb[3] - cb[1])
        ccy = 0.5 * (cb[1] + cb[3])
        cand_conf = float(cand["det_conf"]) * float(cand.get("ocr_conf", 1.0))
        _, cand_code = canonicalize_subject_text(cand.get("raw_text", ""))

        matched_anchor: Optional[Dict[str, Any]] = None
        for anc in merged:
            ab = anc["bbox"]
            aw = max(1.0, ab[2] - ab[0])
            ah = max(1.0, ab[3] - ab[1])
            acy = 0.5 * (ab[1] + ab[3])

            inter_x = max(0.0, min(ab[2], cb[2]) - max(ab[0], cb[0]))
            x_overlap = inter_x / min(aw, cw)
            if x_overlap < 0.55:
                continue

            inter_y = max(0.0, min(ab[3], cb[3]) - max(ab[1], cb[1]))
            y_overlap = inter_y / min(ah, ch)
            cy_diff = abs(acy - ccy)

            if y_overlap >= 0.25 or cy_diff < 0.45 * median_row_gap:
                # Bảo vệ an toàn: không bao giờ gộp 2 môn học hợp lệ khác mã nhau nếu không đè trực tiếp lên nhau
                _, anc_code = canonicalize_subject_text(anc.get("raw_text", ""))
                if (
                    anc_code
                    and cand_code
                    and anc_code != cand_code
                    and cand_conf >= 0.58
                    and y_overlap < 0.35
                ):
                    continue
                matched_anchor = anc
                break

        if matched_anchor is not None:
            ab = matched_anchor["bbox"]
            matched_anchor["bbox"] = [
                round(min(ab[0], cb[0]), 1),
                round(min(ab[1], cb[1]), 1),
                round(max(ab[2], cb[2]), 1),
                round(max(ab[3], cb[3]), 1),
            ]
            absorbed_ids.add(id(cand))
        else:
            merged.append(cand)

    if absorbed_ids:
        all_dets[:] = [d for d in all_dets if id(d) not in absorbed_ids]

    merged.sort(key=lambda d: 0.5 * (d["bbox"][1] + d["bbox"][3]))
    return merged, median_row_gap


def _estimate_row_tilt_slope(
    diems_by_slot: Dict[str, List[Dict[str, Any]]],
    median_row_gap: float,
) -> float:
    """
    Ước lượng độ nghiêng trang ảnh (slope k = dy / dx) trực tiếp từ lưới các cặp ô điểm lân cận
    (HK1 <-> HK2, HK2 <-> CN) để gióng hàng chính xác ảnh chụp nghiêng mà không cần xoay biến dạng ảnh JPEG gốc.
    """
    slopes: List[float] = []
    max_pair_dy = max(16.0, median_row_gap * 0.42)
    for left_slot, right_slot in (("HK1", "HK2"), ("HK2", "CN")):
        left_cells = diems_by_slot.get(left_slot, [])
        right_cells = diems_by_slot.get(right_slot, [])
        for lc in left_cells:
            if not right_cells:
                continue
            rc = min(right_cells, key=lambda r: abs(r["cy"] - lc["cy"]))
            dx = rc["cx"] - lc["cx"]
            dy = rc["cy"] - lc["cy"]
            if dx > 25.0 and abs(dy) <= max_pair_dy:
                slopes.append(dy / dx)
    if len(slopes) < 3:
        return 0.0
    k = float(np.median(slopes))
    return float(np.clip(k, -0.12, 0.12))


class PaddleProvider:
    """
    Provider nhận diện học bạ 6 lớp (PicoDet-L 640x640 + 2 chuyên gia PaddleOCR PPLCNetV3)
    kèm bộ hậu xử lý chuẩn hóa tiếng Việt & gióng bảng bù góc nghiêng.
    """

    def __init__(self) -> None:
        self.engine = _get_engine()

    def extract(
        self,
        image_bytes: bytes,
        *,
        hint_name: Optional[str] = None,
        hint_grade: Optional[int] = None,
    ) -> TranscriptResult:
        t0 = time.perf_counter()
        if image_bytes[:4] == b"%PDF":
            image_bytes = normalize_document_to_jpeg(image_bytes)

        arr = np.frombuffer(image_bytes, dtype=np.uint8)
        bgr = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if bgr is None:
            raise ValueError("Không thể giải mã tệp ảnh học bạ")

        img_h, img_w = bgr.shape[:2]
        dets = self.engine.run_raw(bgr)

        # 1. Chọn Họ tên học sinh tốt nhất (loại bỏ nhầm tên Huyện/Trường nếu có nhiều box ho_ten)
        ho_tens = sorted(
            [d for d in dets if d["class_name"] == "ho_ten" and d.get("text")],
            key=lambda x: (is_plausible_student_name(x["text"]), x["det_conf"] * x.get("ocr_conf", 1.0)),
            reverse=True,
        )
        student_name: Optional[str] = ho_tens[0]["text"] if ho_tens else None
        student_name_bbox: Optional[List[float]] = (
            _norm_xywh(ho_tens[0]["bbox"], img_w, img_h) if ho_tens else None
        )

        # 2. Chọn Lớp & Khối lớp (10 | 11 | 12) tốt nhất
        lops = sorted(
            [d for d in dets if d["class_name"] == "lop" and d.get("text")],
            key=lambda x: (
                x.get("parsed_grade") in (10, 11, 12),
                x["det_conf"] * x.get("ocr_conf", 1.0),
            ),
            reverse=True,
        )
        class_name: Optional[str] = lops[0]["text"] if lops else None
        class_bbox: Optional[List[float]] = (
            _norm_xywh(lops[0]["bbox"], img_w, img_h) if lops else None
        )
        grade_level: Optional[int] = lops[0].get("parsed_grade") if lops else None

        # 3. Xác định vùng bảng điểm chính
        bang_diems = sorted(
            [d for d in dets if d["class_name"] == "bang_diem"],
            key=lambda x: x["det_conf"],
            reverse=True,
        )
        main_table_box = bang_diems[0]["bbox"] if bang_diems else [0.0, 0.0, float(img_w), float(img_h)]

        def _in_main_table(b: List[float]) -> bool:
            cx, cy = 0.5 * (b[0] + b[2]), 0.5 * (b[1] + b[3])
            pad = 35.0
            return (
                main_table_box[0] - pad <= cx <= main_table_box[2] + pad
                and main_table_box[1] - pad <= cy <= main_table_box[3] + pad
            )

        # 4. Xác định 3 cột điểm (HK1, HK2, CN), loại bỏ cột thứ 4 'Sau KT lại' nếu có
        raw_cols = sorted(
            [
                d
                for d in dets
                if d["class_name"] == "tieu_de_cot"
                and _in_main_table(d["bbox"])
                and float(d["det_conf"]) * float(d.get("ocr_conf", 1.0)) >= 0.45
                and not _is_retest_column(d.get("raw_text", ""))
            ],
            key=lambda d: 0.5 * (d["bbox"][0] + d["bbox"][2]),
        )

        columns: List[Dict[str, Any]] = []
        used_slots: set[str] = set()
        for idx, c in enumerate(raw_cols):
            slot = _normalize_col_slot(c.get("text", ""), idx)
            if slot not in ("HK1", "HK2", "CN") or slot in used_slots:
                continue
            used_slots.add(slot)
            columns.append(
                {
                    "slot": slot,
                    "cx": 0.5 * (c["bbox"][0] + c["bbox"][2]),
                    "cy": 0.5 * (c["bbox"][1] + c["bbox"][3]),
                }
            )

        raw_mons = [d for d in dets if d["class_name"] == "ten_mon" and _in_main_table(d["bbox"])]
        mons, median_row_gap = _merge_same_cell_subject_boxes(raw_mons, dets)
        mon_right_edge = (
            float(np.median([m["bbox"][2] for m in mons])) if mons else main_table_box[0]
        )

        diems = [
            d
            for d in dets
            if d["class_name"] == "o_diem"
            and _in_main_table(d["bbox"])
            and 0.5 * (d["bbox"][0] + d["bbox"][2]) >= mon_right_edge - 15.0
        ]

        if len(columns) < 2 and diems:
            columns = _cluster_3_columns_from_scores(diems)

        # Gán mỗi o_diem vào cột gần nhất và lọc bỏ ô thuộc cột thứ 4 bên phải CN (Sau KT lại)
        columns.sort(key=lambda c: c["cx"])
        avg_col_gap = (
            (columns[-1]["cx"] - columns[0]["cx"]) / float(max(1, len(columns) - 1))
            if len(columns) >= 2
            else 95.0
        )
        max_valid_x = (
            columns[-1]["cx"] + max(65.0, avg_col_gap * 0.85)
            if columns
            else float(img_w)
        )

        diems_by_slot: Dict[str, List[Dict[str, Any]]] = {"HK1": [], "HK2": [], "CN": []}
        for dm in diems:
            cx = 0.5 * (dm["bbox"][0] + dm["bbox"][2])
            cy = 0.5 * (dm["bbox"][1] + dm["bbox"][3])
            if cx > max_valid_x:
                continue
            dm["cx"] = cx
            dm["cy"] = cy
            if columns:
                nearest_col = min(columns, key=lambda c: abs(cx - c["cx"]))
                slot = nearest_col["slot"]
            else:
                slot = "CN"
            if slot in diems_by_slot:
                diems_by_slot[slot].append(dm)

        # 5. Gióng hàng môn học <-> ô điểm có bù góc nghiêng trang ảnh
        tilt_k = _estimate_row_tilt_slope(diems_by_slot, median_row_gap)

        # Chỉ cho phép các box ten_mon hợp lệ (hoặc có độ tự tin >= 0.45) tham gia giành ô điểm 1-1
        eligible_row_indices = [
            mi
            for mi, m in enumerate(mons)
            if float(m["det_conf"]) * float(m.get("ocr_conf", 1.0)) >= 0.45
            or canonicalize_subject_text(m.get("raw_text", ""))[0] != ""
        ]

        row_cells: List[Dict[str, Dict[str, Any]]] = [{} for _ in mons]
        if mons:
            for slot, slot_cells in diems_by_slot.items():
                # Khớp 1-1 ưu tiên khoảng cách dọc sau khi bù nghiêng để một ô điểm không bị gán nhầm và một hàng không bị trượt
                candidates_pairs: List[Tuple[float, int, int]] = []
                for di, dm in enumerate(slot_cells):
                    h_d = dm["bbox"][3] - dm["bbox"][1]
                    for mi in eligible_row_indices:
                        m = mons[mi]
                        cx_m = 0.5 * (m["bbox"][0] + m["bbox"][2])
                        cy_m = 0.5 * (m["bbox"][1] + m["bbox"][3])
                        h_m = m["bbox"][3] - m["bbox"][1]
                        expected_y = cy_m + tilt_k * (dm["cx"] - cx_m)
                        dist_y = abs(dm["cy"] - expected_y)
                        tol_y = max(0.75 * 0.5 * (h_m + h_d), 0.48 * median_row_gap)
                        if dist_y <= tol_y:
                            candidates_pairs.append((dist_y, mi, di))
                candidates_pairs.sort(key=lambda t: t[0])
                used_rows: set[int] = set()
                used_diems: set[int] = set()
                for _, mi, di in candidates_pairs:
                    if mi in used_rows or di in used_diems:
                        continue
                    used_rows.add(mi)
                    used_diems.add(di)
                    row_cells[mi][slot] = slot_cells[di]

        # 6. Hậu xử lý tên môn (kiểu HocBa Studio) & gom danh sách 13 môn xét tuyển
        subjects_by_code: Dict[str, SubjectScore] = {}
        for m, cells in zip(mons, row_cells):
            row_is_pf = any(c.get("is_pass_fail", False) for c in cells.values())
            canon_name, subj_code = canonicalize_subject_text(m.get("raw_text", ""), is_pass_fail=row_is_pf)
            # Cập nhật text chuẩn hóa ngay trên detection box để hiển thị sạch ở cổng Cán bộ
            m["text"] = canon_name or m.get("text", "")

            if not subj_code:
                continue

            hk1_cell = cells.get("HK1")
            hk2_cell = cells.get("HK2")
            cn_cell = cells.get("CN")

            hk1_val = hk1_cell.get("numeric_score") if hk1_cell else None
            hk2_val = hk2_cell.get("numeric_score") if hk2_cell else None
            cn_val = cn_cell.get("numeric_score") if cn_cell else None

            # Bỏ qua các dòng môn tự chọn để trống điểm trên phôi học bạ GDPT 2018
            if hk1_val is None and hk2_val is None and cn_val is None:
                continue

            hk1_bbox = _norm_xywh(hk1_cell["bbox"], img_w, img_h) if hk1_cell else None
            hk2_bbox = _norm_xywh(hk2_cell["bbox"], img_w, img_h) if hk2_cell else None
            cn_bbox = _norm_xywh(cn_cell["bbox"], img_w, img_h) if cn_cell else None

            primary_cell = cn_cell or hk2_cell or hk1_cell
            cell_conf = (
                float(primary_cell["det_conf"]) * float(primary_cell.get("ocr_conf", 1.0))
                if primary_cell
                else float(m["det_conf"]) * float(m.get("ocr_conf", 1.0))
            )

            cand_subj = SubjectScore(
                code=subj_code,
                raw_name=canon_name,
                hk1=hk1_val,
                hk2=hk2_val,
                cn=cn_val,
                conf=round(min(1.0, max(0.0, cell_conf)), 4),
                cell_bbox=cn_bbox or hk2_bbox or hk1_bbox,
                hk1_bbox=hk1_bbox,
                hk2_bbox=hk2_bbox,
            )

            # Khử trùng mã môn (ưu tiên dòng có đủ điểm CN và độ tin cậy cao hơn)
            prev = subjects_by_code.get(subj_code)
            if prev is None:
                subjects_by_code[subj_code] = cand_subj
            else:
                prev_rank = (
                    prev.cn is not None,
                    sum(v is not None for v in (prev.hk1, prev.hk2, prev.cn)),
                    prev.conf,
                )
                curr_rank = (
                    cand_subj.cn is not None,
                    sum(v is not None for v in (cand_subj.hk1, cand_subj.hk2, cand_subj.cn)),
                    cand_subj.conf,
                )
                if curr_rank > prev_rank:
                    subjects_by_code[subj_code] = cand_subj

        # 7. Đóng gói danh sách 6-class boxes chuẩn hóa [x, y, w, h] trong 0..1
        boxes_out: List[Box] = []
        for d in dets:
            comb_conf = float(d["det_conf"]) * float(d.get("ocr_conf", 1.0))
            boxes_out.append(
                Box(
                    cls=d["class_name"],
                    bbox=_norm_xywh(d["bbox"], img_w, img_h),
                    text=str(d.get("text", "")),
                    conf=round(min(1.0, max(0.0, comb_conf)), 4),
                )
            )

        elapsed_ms = int((time.perf_counter() - t0) * 1000)
        return TranscriptResult(
            student_name=student_name,
            student_name_bbox=student_name_bbox,
            class_name=class_name,
            class_bbox=class_bbox,
            grade_level=grade_level,
            subjects=list(subjects_by_code.values()),
            boxes=boxes_out,
            model_version=settings.OCR_MODEL_VERSION or "picodet-6cls-paddle-v1.0",
            elapsed_ms=elapsed_ms,
        )
