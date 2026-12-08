import hashlib
import random
import time
from typing import Optional

from app.core.config import settings
from app.ocr.base import Box, SubjectScore, TranscriptResult
from app.ocr.subject_mapping import SUBJECT_DISPLAY_NAMES, SUBJECT_ORDER


class MockProvider:
    """Mock OCR provider generating realistic transcript scores and grid bounding boxes for inline <canvas> crops."""

    def __init__(self, error_rate: Optional[float] = None) -> None:
        self.error_rate = settings.MOCK_ERROR_RATE if error_rate is None else error_rate
        self.model_version = settings.OCR_MODEL_VERSION or "mock-v1.0"

    def extract(
        self,
        image_bytes: bytes,
        *,
        hint_name: Optional[str] = None,
        hint_grade: Optional[int] = None,
    ) -> TranscriptResult:
        t0 = time.perf_counter()
        digest = hashlib.sha256(image_bytes or b"mock").hexdigest()
        rng = random.Random(int(digest[:12], 16) ^ (hint_grade or 10))

        grade = hint_grade if hint_grade in (10, 11, 12) else 10
        student_name = (hint_name or "Nguyễn Văn An").strip() or "Nguyễn Văn An"
        class_name = f"{grade}A{rng.randint(1, 8)}"

        if self.error_rate > 0 and rng.random() < self.error_rate * 0.5:
            student_name = "Trần Thị Minh Thư"
        if self.error_rate > 0 and rng.random() < self.error_rate * 0.4:
            wrong_grade = 11 if grade == 10 else 10
            class_name = f"{wrong_grade}A2"
            parsed_grade = wrong_grade
        else:
            parsed_grade = grade

        student_name_bbox = [0.18, 0.085, 0.40, 0.042]
        class_bbox = [0.68, 0.085, 0.14, 0.042]
        boxes: list[Box] = [
            Box(cls="ho_ten", bbox=student_name_bbox, text=student_name, conf=0.96),
            Box(cls="lop", bbox=class_bbox, text=class_name, conf=0.95),
            Box(cls="bang_diem", bbox=[0.06, 0.16, 0.88, 0.78], text="", conf=0.98),
            Box(cls="tieu_de_cot", bbox=[0.50, 0.17, 0.11, 0.04], text="HK1", conf=0.97),
            Box(cls="tieu_de_cot", bbox=[0.64, 0.17, 0.11, 0.04], text="HK2", conf=0.97),
            Box(cls="tieu_de_cot", bbox=[0.78, 0.17, 0.13, 0.04], text="CN", conf=0.98),
        ]

        subjects: list[SubjectScore] = []
        row_h = 0.052
        start_y = 0.23
        for idx, code in enumerate(SUBJECT_ORDER):
            y = round(start_y + idx * row_h, 4)
            base = rng.uniform(6.4, 9.2)
            hk1 = round(min(9.9, max(6.0, base + rng.uniform(-0.4, 0.4))), 1)
            hk2 = round(min(9.9, max(6.0, base + rng.uniform(-0.3, 0.5))), 1)
            cn = round((hk1 + 2.0 * hk2) / 3.0, 1)

            conf = round(rng.uniform(0.86, 0.99), 2)
            if self.error_rate > 0 and rng.random() < self.error_rate:
                conf = round(rng.uniform(0.62, 0.77), 2)

            if self.error_rate > 0 and idx == 0 and rng.random() < self.error_rate * 0.5:
                cn = round(min(9.8, cn + 0.5), 1)

            raw_name = SUBJECT_DISPLAY_NAMES[code]
            h_box = round(row_h - 0.006, 4)
            hk1_bbox = [0.50, y, 0.11, h_box]
            hk2_bbox = [0.64, y, 0.11, h_box]
            cell_bbox = [0.78, y, 0.13, h_box]

            boxes.append(Box(cls="ten_mon", bbox=[0.08, y, 0.38, h_box], text=raw_name, conf=0.95))
            boxes.append(Box(cls="o_diem", bbox=hk1_bbox, text=str(hk1), conf=conf))
            boxes.append(Box(cls="o_diem", bbox=hk2_bbox, text=str(hk2), conf=conf))
            boxes.append(Box(cls="o_diem", bbox=cell_bbox, text=str(cn), conf=conf))

            subjects.append(
                SubjectScore(
                    code=code,
                    raw_name=raw_name,
                    hk1=hk1,
                    hk2=hk2,
                    cn=cn,
                    conf=conf,
                    cell_bbox=cell_bbox,
                    hk1_bbox=hk1_bbox,
                    hk2_bbox=hk2_bbox,
                )
            )

        elapsed_ms = max(120, int((time.perf_counter() - t0) * 1000) + 180)
        return TranscriptResult(
            student_name=student_name,
            student_name_bbox=student_name_bbox,
            class_name=class_name,
            class_bbox=class_bbox,
            grade_level=parsed_grade,
            subjects=subjects,
            boxes=boxes,
            model_version=self.model_version,
            elapsed_ms=elapsed_ms,
        )
