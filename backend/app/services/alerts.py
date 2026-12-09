import io
from typing import Optional

import imagehash
from PIL import Image
from rapidfuzz import fuzz
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.vn_text import remove_accents
from app.models.admission import (
    AdmissionProfile,
    ApplicationWish,
    TranscriptDocument,
    TranscriptScore,
    VerificationAlert,
)
from app.models.operations import SystemSetting
from app.ocr.subject_mapping import SUBJECT_DISPLAY_NAMES


DEFAULT_THRESHOLDS = {
    "name_similarity_min": 85.0,
    "low_confidence_threshold": 0.80,
    "formula_diff_max": 0.16,
    "phash_max_distance": 4,
}


def compute_image_phash(image_bytes: bytes) -> Optional[str]:
    try:
        img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        return str(imagehash.phash(img))
    except Exception:
        return None


def phash_distance(h1: str, h2: str) -> int:
    try:
        return imagehash.hex_to_hash(h1) - imagehash.hex_to_hash(h2)
    except Exception:
        return 999


async def get_alert_thresholds(db: AsyncSession) -> dict:
    from app.core.cache import cache_service

    cached = await cache_service.get_json("config:alert_thresholds")
    if cached is not None:
        return cached
    res = await db.execute(select(SystemSetting).where(SystemSetting.key == "alert_thresholds"))
    row = res.scalar_one_or_none()
    if row and isinstance(row.value, dict):
        merged = dict(DEFAULT_THRESHOLDS)
        merged.update(row.value)
    else:
        merged = dict(DEFAULT_THRESHOLDS)
    await cache_service.set_json("config:alert_thresholds", merged, ttl_seconds=60)
    return merged


async def recompute_profile_alerts(db: AsyncSession, profile: AdmissionProfile) -> list[VerificationAlert]:
    thresholds = await get_alert_thresholds(db)
    name_min = float(thresholds.get("name_similarity_min", 85.0))
    conf_min = float(thresholds.get("low_confidence_threshold", 0.80))
    formula_max = float(thresholds.get("formula_diff_max", 0.20))
    phash_max = int(thresholds.get("phash_max_distance", 4))

    await db.execute(delete(VerificationAlert).where(VerificationAlert.profile_id == profile.id))

    docs_res = await db.execute(
        select(TranscriptDocument).where(TranscriptDocument.profile_id == profile.id)
    )
    docs = docs_res.scalars().all()

    scores_res = await db.execute(
        select(TranscriptScore).where(TranscriptScore.profile_id == profile.id)
    )
    scores = scores_res.scalars().all()

    wishes_res = await db.execute(
        select(ApplicationWish).where(ApplicationWish.profile_id == profile.id)
    )
    wishes = wishes_res.scalars().all()

    alerts: list[VerificationAlert] = []
    declared_norm = remove_accents(profile.full_name)

    # Other docs in the same round for duplicate image check
    other_docs_res = await db.execute(
        select(TranscriptDocument, AdmissionProfile.profile_code)
        .join(AdmissionProfile, TranscriptDocument.profile_id == AdmissionProfile.id)
        .where(
            AdmissionProfile.round_id == profile.round_id,
            TranscriptDocument.phash.isnot(None),
        )
    )
    all_round_docs = other_docs_res.all()

    seen_hashes_in_profile: list[tuple[int, str]] = []
    for doc in docs:
        if doc.manual_entry:
            continue
        # 1. NAME_MISMATCH
        if doc.ocr_student_name and declared_norm:
            ocr_norm = remove_accents(doc.ocr_student_name)
            sim = fuzz.token_sort_ratio(declared_norm, ocr_norm)
            if sim < name_min:
                alerts.append(
                    VerificationAlert(
                        profile_id=profile.id,
                        code="NAME_MISMATCH",
                        severity="RED",
                        grade_level=doc.grade_level,
                        staff_message=f'Họ tên trên học bạ lớp {doc.grade_level}: "{doc.ocr_student_name}" (giống {sim:.0f}%)',
                        candidate_message=f"Họ tên trên học bạ lớp {doc.grade_level} chưa khớp với họ tên bạn khai báo",
                    )
                )

        # 2. GRADE_MISMATCH
        if doc.ocr_grade_level is not None and doc.ocr_grade_level != doc.grade_level:
            alerts.append(
                VerificationAlert(
                    profile_id=profile.id,
                    code="GRADE_MISMATCH",
                    severity="RED",
                    grade_level=doc.grade_level,
                    staff_message=f'Ô lớp {doc.grade_level} nhưng học bạ ghi "{doc.ocr_class_name or doc.ocr_grade_level}"',
                    candidate_message=f"Ảnh tải lên ô lớp {doc.grade_level} có vẻ là học bạ lớp khác",
                )
            )

        # 3. DUPLICATE_IMAGE
        if doc.phash:
            for prev_grade, prev_hash in seen_hashes_in_profile:
                if phash_distance(doc.phash, prev_hash) <= phash_max:
                    alerts.append(
                        VerificationAlert(
                            profile_id=profile.id,
                            code="DUPLICATE_IMAGE",
                            severity="RED",
                            grade_level=doc.grade_level,
                            staff_message=f"Ảnh lớp {doc.grade_level} trùng với ảnh lớp {prev_grade} trong cùng hồ sơ",
                            candidate_message="Ảnh học bạ bị trùng, vui lòng tải đúng ảnh từng lớp",
                        )
                    )
                    break
            seen_hashes_in_profile.append((doc.grade_level, doc.phash))

            for other_doc, other_code in all_round_docs:
                if other_doc.profile_id != profile.id and other_doc.phash:
                    if phash_distance(doc.phash, other_doc.phash) <= phash_max:
                        alerts.append(
                            VerificationAlert(
                                profile_id=profile.id,
                                code="DUPLICATE_IMAGE",
                                severity="RED",
                                grade_level=doc.grade_level,
                                staff_message=f"Ảnh lớp {doc.grade_level} trùng với hồ sơ {other_code or f'#{other_doc.profile_id}'}",
                                candidate_message="Ảnh học bạ bị trùng, vui lòng tải đúng ảnh từng lớp",
                            )
                        )
                        break

    # 4, 5, 6. Subject-level alerts
    for sc in scores:
        subj_label = SUBJECT_DISPLAY_NAMES.get(sc.subject_code, sc.subject_code)
        # SCORE_EDITED
        if sc.ocr_cn is not None and sc.confirmed_cn is not None and abs(sc.ocr_cn - sc.confirmed_cn) > 0.01:
            alerts.append(
                VerificationAlert(
                    profile_id=profile.id,
                    code="SCORE_EDITED",
                    severity="YELLOW",
                    grade_level=sc.grade_level,
                    subject_code=sc.subject_code,
                    staff_message=f"{subj_label} {sc.grade_level}: máy đọc {sc.ocr_cn:.1f} → thí sinh sửa {sc.confirmed_cn:.1f}",
                    candidate_message="",
                )
            )
        # FORMULA_ANOMALY
        hk1 = sc.confirmed_hk1 if sc.confirmed_hk1 is not None else sc.ocr_hk1
        hk2 = sc.confirmed_hk2 if sc.confirmed_hk2 is not None else sc.ocr_hk2
        cn = sc.confirmed_cn if sc.confirmed_cn is not None else sc.ocr_cn
        if hk1 is not None and hk2 is not None and cn is not None:
            expected_cn = (hk1 + 2.0 * hk2) / 3.0
            if abs(expected_cn - cn) > formula_max:
                alerts.append(
                    VerificationAlert(
                        profile_id=profile.id,
                        code="FORMULA_ANOMALY",
                        severity="YELLOW",
                        grade_level=sc.grade_level,
                        subject_code=sc.subject_code,
                        staff_message=f"Điểm CN lệch công thức tại {subj_label} lớp {sc.grade_level} (({hk1}+2×{hk2})/3={expected_cn:.2f} ≠ {cn})",
                        candidate_message="",
                    )
                )
        # LOW_CONFIDENCE
        if sc.conf < conf_min and sc.ocr_cn is not None:
            alerts.append(
                VerificationAlert(
                    profile_id=profile.id,
                    code="LOW_CONFIDENCE",
                    severity="YELLOW",
                    grade_level=sc.grade_level,
                    subject_code=sc.subject_code,
                    staff_message=f"Ảnh mờ tại dòng {subj_label} lớp {sc.grade_level} (độ tin cậy {sc.conf:.2f})",
                    candidate_message=f"Ảnh lớp {sc.grade_level} chưa rõ tại môn {subj_label}, vui lòng kiểm tra lại",
                )
            )

    # 7. NOT_ELIGIBLE
    if wishes and any(not w.is_eligible for w in wishes):
        alerts.append(
            VerificationAlert(
                profile_id=profile.id,
                code="NOT_ELIGIBLE",
                severity="YELLOW",
                staff_message="Có nguyện vọng chưa đạt điều kiện (tổng 3 môn < 18 hoặc hạnh kiểm < Khá)",
                candidate_message="Chưa đạt điều kiện nộp với tổ hợp đã chọn",
            )
        )

    for a in alerts:
        db.add(a)
    await db.flush()
    return alerts
