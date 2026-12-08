from typing import List, Optional, Protocol
from pydantic import BaseModel


class Box(BaseModel):
    cls: str  # bang_diem | tieu_de_cot | ten_mon | o_diem | ho_ten | lop
    bbox: List[float]  # normalized [x, y, w, h] in 0..1
    text: str = ""
    conf: float = 1.0


class SubjectScore(BaseModel):
    code: str
    raw_name: str
    hk1: Optional[float] = None
    hk2: Optional[float] = None
    cn: Optional[float] = None
    conf: float = 1.0
    cell_bbox: Optional[List[float]] = None  # normalized [x, y, w, h] of CN cell for inline <canvas> crop
    hk1_bbox: Optional[List[float]] = None
    hk2_bbox: Optional[List[float]] = None


class TranscriptResult(BaseModel):
    student_name: Optional[str] = None
    student_name_bbox: Optional[List[float]] = None
    class_name: Optional[str] = None
    class_bbox: Optional[List[float]] = None
    grade_level: Optional[int] = None
    subjects: List[SubjectScore]
    boxes: List[Box] = []
    model_version: str = "unknown"
    elapsed_ms: int = 0


class OCRProvider(Protocol):
    def extract(
        self,
        image_bytes: bytes,
        *,
        hint_name: Optional[str] = None,
        hint_grade: Optional[int] = None,
    ) -> TranscriptResult:
        ...
