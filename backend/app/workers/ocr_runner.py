import asyncio
from datetime import datetime, timezone

from sqlalchemy import delete, select

from app.core.storage import storage_service
from app.db.session import AsyncSessionLocal
from app.models.admission import AdmissionProfile, OcrJob, TranscriptDocument, TranscriptScore
from app.ocr.factory import get_provider
from app.ocr.preprocess import normalize_document_to_jpeg
from app.services.alerts import compute_image_phash, recompute_profile_alerts


_OCR_INFER_LOCK = asyncio.Semaphore(1)


async def process_ocr_job(job_id: int) -> None:
    async with AsyncSessionLocal() as db:
        job_res = await db.execute(select(OcrJob).where(OcrJob.id == job_id))
        job = job_res.scalar_one_or_none()
        if not job:
            return

        doc_res = await db.execute(select(TranscriptDocument).where(TranscriptDocument.id == job.document_id))
        doc = doc_res.scalar_one_or_none()
        if not doc:
            job.status = "failed"
            job.error_msg = "Document not found"
            await db.commit()
            return

        prof_res = await db.execute(select(AdmissionProfile).where(AdmissionProfile.id == doc.profile_id))
        profile = prof_res.scalar_one_or_none()
        if not profile:
            job.status = "failed"
            job.error_msg = "Profile not found"
            await db.commit()
            return

        job.status = "running"
        await db.commit()

        try:
            try:
                raw_bytes = storage_service.get_bytes(doc.object_key)
            except FileNotFoundError:
                from app.models.operations import StoredFileBlob

                blob_row = await db.get(StoredFileBlob, doc.object_key)
                if not blob_row:
                    raise
                raw_bytes = blob_row.data
                storage_service.put_bytes(doc.object_key, raw_bytes, content_type=blob_row.content_type)
            # Handle PDF -> JPG page extraction (pypdfium2) and EXIF orientation transpose
            try:
                image_bytes = normalize_document_to_jpeg(raw_bytes)
                if doc.object_key.lower().endswith(".pdf"):
                    jpg_key = doc.object_key[:-4] + "_page1.jpg"
                    storage_service.put_bytes(jpg_key, image_bytes, content_type="image/jpeg")
                    doc.object_key = jpg_key
                else:
                    storage_service.put_bytes(doc.object_key, image_bytes, content_type="image/jpeg")
            except Exception:
                image_bytes = raw_bytes

            from app.core.config import settings as app_settings

            if app_settings.is_postgres and not doc.object_key.startswith("real25/"):
                from app.models.operations import StoredFileBlob

                blob = await db.get(StoredFileBlob, doc.object_key)
                if blob:
                    blob.data = image_bytes
                    blob.content_type = "image/jpeg"
                else:
                    db.add(StoredFileBlob(object_key=doc.object_key, content_type="image/jpeg", data=image_bytes))

            doc.phash = await asyncio.to_thread(compute_image_phash, image_bytes)

            async with _OCR_INFER_LOCK:
                provider = await asyncio.to_thread(get_provider)
                result = await asyncio.to_thread(
                    provider.extract,
                    image_bytes,
                    hint_name=profile.full_name or "Nguyễn Văn An",
                    hint_grade=doc.grade_level,
                )

            doc.ocr_student_name = result.student_name
            doc.ocr_class_name = result.class_name
            doc.ocr_grade_level = result.grade_level
            doc.boxes_json = [b.model_dump() for b in result.boxes]
            doc.name_bbox = result.student_name_bbox
            doc.class_bbox = result.class_bbox
            doc.model_version = result.model_version
            doc.manual_entry = False

            await db.execute(
                delete(TranscriptScore).where(
                    TranscriptScore.profile_id == profile.id,
                    TranscriptScore.grade_level == doc.grade_level,
                )
            )
            for s in result.subjects:
                db.add(
                    TranscriptScore(
                        profile_id=profile.id,
                        document_id=doc.id,
                        grade_level=doc.grade_level,
                        subject_code=s.code,
                        raw_name=s.raw_name,
                        ocr_hk1=s.hk1,
                        ocr_hk2=s.hk2,
                        ocr_cn=s.cn,
                        confirmed_hk1=s.hk1,
                        confirmed_hk2=s.hk2,
                        confirmed_cn=s.cn,
                        conf=s.conf,
                        cell_bbox=s.cell_bbox,
                        hk1_bbox=s.hk1_bbox,
                        hk2_bbox=s.hk2_bbox,
                        is_edited=False,
                    )
                )

            await db.flush()
            await recompute_profile_alerts(db, profile)

            job.status = "done"
            job.model_version = result.model_version
            job.elapsed_ms = result.elapsed_ms
            job.finished_at = datetime.now(timezone.utc)
            await db.commit()
            from app.core.cache import cache_service

            await cache_service.delete_prefix("staff:")
        except Exception as exc:
            job.status = "failed"
            job.error_msg = str(exc)
            job.finished_at = datetime.now(timezone.utc)
            await db.commit()
