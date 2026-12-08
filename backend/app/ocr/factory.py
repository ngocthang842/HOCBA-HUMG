from app.core.config import settings
from app.ocr.base import OCRProvider
from app.ocr.mock_provider import MockProvider
from app.ocr.rapid_provider import RapidOCRProvider


def get_provider() -> OCRProvider:
    provider_name = (settings.OCR_PROVIDER or "mock").strip().lower()
    if provider_name == "rapid":
        return RapidOCRProvider()
    if provider_name == "paddle":
        try:
            from app.ocr.paddle_provider import PaddleProvider  # type: ignore

            return PaddleProvider()
        except ImportError as exc:
            raise RuntimeError(
                "PaddleProvider chưa được cài đặt. Xem docs/HUONG_DAN_CAM_MODEL.md để cài đặt khi train xong."
            ) from exc
    return MockProvider()
