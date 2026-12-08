import re
import time
from typing import Optional

from app.ocr.base import Box, OCRProvider, SubjectScore, TranscriptResult
from app.ocr.subject_mapping import map_subject_name


class RapidOCRProvider:
    """Adapter for RapidOCR fallback before custom PicoDet + PaddleOCR model is ready."""

    def __init__(self) -> None:
        self.model_version = "rapidocr-fallback-v1"
        try:
            from rapidocr_onnxruntime import RapidOCR  # type: ignore

            self._engine = RapidOCR()
        except ImportError:
            self._engine = None

    def extract(
        self,
        image_bytes: bytes,
        *,
        hint_name: Optional[str] = None,
        hint_grade: Optional[int] = None,
    ) -> TranscriptResult:
        if self._engine is None:
            raise RuntimeError(
                "rapidocr-onnxruntime chưa được cài đặt. Đặt OCR_PROVIDER=mock hoặc cài rapidocr-onnxruntime."
            )
        t0 = time.perf_counter()
        result, _ = self._engine(image_bytes)
        boxes: list[Box] = []
        subjects: list[SubjectScore] = []
        detected_name = hint_name
        detected_class = f"{hint_grade or 10}A1"

        if result:
            for item in result:
                pts, text, conf = item[0], str(item[1]).strip(), float(item[2])
                xs = [p[0] for p in pts]
                ys = [p[1] for p in pts]
                # Fallback normalized box
                bbox = [float(min(xs)), float(min(ys)), float(max(xs) - min(xs)), float(max(ys) - min(ys))]
                code = map_subject_name(text)
                if code:
                    subjects.append(SubjectScore(code=code, raw_name=text, conf=conf, cell_bbox=bbox))
                    boxes.append(Box(cls="ten_mon", bbox=bbox, text=text, conf=conf))
                elif re.search(r"\b(10|11|12)[A-Z]\d+\b", text):
                    detected_class = re.search(r"\b(10|11|12)[A-Z]\d+\b", text).group(0)  # type: ignore
                    boxes.append(Box(cls="lop", bbox=bbox, text=detected_class, conf=conf))

        grade_match = re.match(r"^(10|11|12)", detected_class or "")
        grade_level = int(grade_match.group(1)) if grade_match else hint_grade
        elapsed_ms = int((time.perf_counter() - t0) * 1000)
        return TranscriptResult(
            student_name=detected_name,
            class_name=detected_class,
            grade_level=grade_level,
            subjects=subjects,
            boxes=boxes,
            model_version=self.model_version,
            elapsed_ms=elapsed_ms,
        )
