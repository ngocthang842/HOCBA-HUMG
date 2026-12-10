import asyncio
import json
import uuid
from datetime import datetime, timezone
from typing import Dict, List, Optional

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import delete, func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import write_audit_log
from app.core.config import settings
from app.core.rbac import CurrentUserContext, get_current_user_context
from app.core.security import decrypt_pii, encrypt_pii, hash_lookup
from app.core.storage import storage_service
from app.core.vn_text import remove_accents
from app.db.session import AsyncSessionLocal, get_db
from app.models.admission import (
    AdmissionProfile,
    ApplicationWish,
    OcrJob,
    PriorityProof,
    TranscriptDocument,
    TranscriptScore,
    VerificationAlert,
)
from app.models.catalog import AdmissionRound, HighSchool, Major, SubjectCombination
from app.models.operations import SupportTicket, TicketMessage
from app.ocr.subject_mapping import SUBJECT_DISPLAY_NAMES, SUBJECT_ORDER
from app.scoring import (
    calc_combination_score,
    calc_subject_averages,
    get_probability_label,
)
from app.services.alerts import get_alert_thresholds, recompute_profile_alerts
from app.services.notification_service import send_notification
from app.services.pdf_service import generate_admission_letter_pdf, generate_registration_pdf
from app.workers.ocr_runner import process_ocr_job

router = APIRouter(prefix="/candidate", tags=["Candidate"])


class WishInput(BaseModel):
    major_code: str
    combo_code: str


class ProofInput(BaseModel):
    proof_type: str = "OTHER"
    file_name: str
    object_key: str


class ProfileDraftUpdate(BaseModel):
    current_step: Optional[int] = None
    full_name: Optional[str] = None
    dob: Optional[str] = None
    gender: Optional[str] = None
    cccd: Optional[str] = None
    ethnicity: Optional[str] = None
    phone: Optional[str] = None
    parent_phone: Optional[str] = None
    email: Optional[str] = None
    province_code: Optional[str] = None
    province_name: Optional[str] = None
    commune_code: Optional[str] = None
    commune_name: Optional[str] = None
    address_detail: Optional[str] = None
    high_school_10_code: Optional[str] = None
    high_school_10_name: Optional[str] = None
    high_school_11_code: Optional[str] = None
    high_school_11_name: Optional[str] = None
    high_school_12_code: Optional[str] = None
    high_school_12_name: Optional[str] = None
    priority_area: Optional[str] = None
    priority_group: Optional[str] = None
    graduation_year: Optional[int] = None
    conduct_10: Optional[str] = None
    conduct_11: Optional[str] = None
    conduct_12: Optional[str] = None
    declaration_accepted: Optional[bool] = None
    wishes: Optional[List[WishInput]] = None
    proofs: Optional[List[ProofInput]] = None


class PresignRequest(BaseModel):
    kind: str = "transcript"  # transcript | proof
    grade_level: Optional[int] = None
    file_name: str
    content_type: str = "image/jpeg"


class RegisterTranscriptRequest(BaseModel):
    grade_level: int
    object_key: str


class ScoreCellUpdate(BaseModel):
    grade_level: int
    subject_code: str
    hk1: Optional[float] = None
    hk2: Optional[float] = None
    cn: Optional[float] = None


class BulkScoreUpdate(BaseModel):
    items: List[ScoreCellUpdate]


class SubmitProfileRequest(BaseModel):
    turnstile_token: str = ""
    declaration_accepted: bool = True


class TicketCreateRequest(BaseModel):
    subject: str
    content: str


async def _get_or_create_profile(db: AsyncSession, ctx: CurrentUserContext) -> AdmissionProfile:
    rnd = (await db.execute(select(AdmissionRound).order_by(AdmissionRound.id.desc()))).scalars().first()
    if not rnd:
        raise HTTPException(status_code=400, detail="Chưa có đợt tuyển sinh nào được mở")

    prof = (
        await db.execute(
            select(AdmissionProfile)
            .where(AdmissionProfile.user_id == ctx.user.id, AdmissionProfile.round_id == rnd.id)
            .order_by(AdmissionProfile.id.desc())
        )
    ).scalars().first()
    if prof:
        return prof

    prof = AdmissionProfile(
        user_id=ctx.user.id,
        round_id=rnd.id,
        full_name=ctx.user.full_name or "",
        full_name_unaccent=remove_accents(ctx.user.full_name or ""),
        email=ctx.user.email or "",
        phone_encrypted=ctx.user.phone,
        status="DRAFT",
        current_step=1,
    )
    db.add(prof)
    await db.flush()
    return prof


async def _recompute_wishes(db: AsyncSession, profile: AdmissionProfile) -> list[ApplicationWish]:
    scores_rows = (
        await db.execute(select(TranscriptScore).where(TranscriptScore.profile_id == profile.id))
    ).scalars().all()
    scores_by_grade: Dict[int, Dict[str, Optional[float]]] = {10: {}, 11: {}, 12: {}}
    for s in scores_rows:
        val = s.confirmed_cn if s.confirmed_cn is not None else s.ocr_cn
        scores_by_grade.setdefault(s.grade_level, {})[s.subject_code] = val

    avgs = calc_subject_averages(scores_by_grade)
    from app.core.cache import get_cached_combos_map, get_cached_majors_info

    cmap = await get_cached_combos_map(db)
    majors_info = await get_cached_majors_info(db)

    wishes = (
        await db.execute(
            select(ApplicationWish)
            .where(ApplicationWish.profile_id == profile.id)
            .order_by(ApplicationWish.priority_order)
        )
    ).scalars().all()

    for w in wishes:
        res_c = calc_combination_score(
            w.combo_code,
            avgs,
            profile.priority_area,
            profile.priority_group,
            profile.conduct_10,
            profile.conduct_11,
            profile.conduct_12,
            combinations_map=cmap,
        )
        m_info = majors_info.get(w.major_code)
        bench = m_info["benchmark_ref"] if m_info else 18.0
        if res_c:
            w.three_subject_score = res_c.three_subject_score
            w.priority_score = res_c.priority_score
            w.total_score = res_c.total_score
            w.math_avg = res_c.math_avg
            w.is_eligible = res_c.is_eligible
            w.probability_label = get_probability_label(res_c.total_score, bench, res_c.is_eligible)
        else:
            w.three_subject_score = 0.0
            w.priority_score = 0.0
            w.total_score = 0.0
            w.math_avg = avgs.get("TOAN", 0.0)
            w.is_eligible = False
            w.probability_label = "Chưa đủ điều kiện"

    await db.flush()
    return wishes


async def _serialize_candidate_profile(db: AsyncSession, profile: AdmissionProfile) -> dict:
    thresholds = await get_alert_thresholds(db)
    conf_min = float(thresholds.get("low_confidence_threshold", 0.80))

    docs = (
        await db.execute(select(TranscriptDocument).where(TranscriptDocument.profile_id == profile.id).order_by(TranscriptDocument.grade_level))
    ).scalars().all()
    scores = (
        await db.execute(select(TranscriptScore).where(TranscriptScore.profile_id == profile.id))
    ).scalars().all()
    wishes = (
        await db.execute(select(ApplicationWish).where(ApplicationWish.profile_id == profile.id).order_by(ApplicationWish.priority_order))
    ).scalars().all()
    alerts = (
        await db.execute(select(VerificationAlert).where(VerificationAlert.profile_id == profile.id))
    ).scalars().all()
    proofs = (
        await db.execute(select(PriorityProof).where(PriorityProof.profile_id == profile.id))
    ).scalars().all()

    from app.core.cache import get_cached_majors_info

    majors_info = await get_cached_majors_info(db)

    # Candidate-safe document serialization (NO technical OCR/AI/confidence/bounding-box jargon!)
    doc_items = []
    for d in docs:
        img_url = storage_service.presign_download(d.object_key, expires_sec=300) if (d.object_key and not d.manual_entry) else None
        doc_items.append(
            {
                "id": d.id,
                "grade_level": d.grade_level,
                "object_key": d.object_key,
                "image_url": img_url,
                "manual_entry": d.manual_entry,
                "detected_name": d.ocr_student_name,
                "detected_class": d.ocr_class_name,
                "detected_grade": d.ocr_grade_level,
                "student_name_bbox": d.name_bbox,
                "class_bbox": d.class_bbox,
            }
        )

    formula_max = float(thresholds.get("formula_diff_max", 0.16))
    score_items = []
    scores_by_grade: Dict[int, Dict[str, Optional[float]]] = {10: {}, 11: {}, 12: {}}
    for s in scores:
        cn_val = s.confirmed_cn if s.confirmed_cn is not None else s.ocr_cn
        hk1_val = s.confirmed_hk1 if s.confirmed_hk1 is not None else s.ocr_hk1
        hk2_val = s.confirmed_hk2 if s.confirmed_hk2 is not None else s.ocr_hk2
        scores_by_grade.setdefault(s.grade_level, {})[s.subject_code] = cn_val
        formula_mismatch = (
            hk1_val is not None
            and hk2_val is not None
            and cn_val is not None
            and abs((hk1_val + 2.0 * hk2_val) / 3.0 - cn_val) > formula_max
        )
        score_items.append(
            {
                "id": s.id,
                "grade_level": s.grade_level,
                "subject_code": s.subject_code,
                "subject_name": SUBJECT_DISPLAY_NAMES.get(s.subject_code, s.subject_code),
                "hk1": hk1_val,
                "hk2": hk2_val,
                "cn": cn_val,
                "original_cn": s.ocr_cn,
                "needs_check": False,
                "is_edited": s.is_edited,
                "cell_bbox": s.cell_bbox,
                "hk1_bbox": s.hk1_bbox,
                "hk2_bbox": s.hk2_bbox,
                "highlight_region": s.cell_bbox,
            }
        )

    avgs = calc_subject_averages(scores_by_grade)

    wish_items = []
    for w in wishes:
        m_info = majors_info.get(w.major_code)
        wish_items.append(
            {
                "id": w.id,
                "priority_order": w.priority_order,
                "major_code": w.major_code,
                "major_name": m_info["name"] if m_info else w.major_code,
                "combo_code": w.combo_code,
                "three_subject_score": w.three_subject_score,
                "priority_score": w.priority_score,
                "total_score": w.total_score,
                "benchmark": m_info["benchmark_ref"] if m_info else 18.0,
                "is_eligible": w.is_eligible,
                "probability_label": w.probability_label,
                "admission_status": w.admission_status,
            }
        )

    # Candidate-safe alerts (filter out staff-only messages with empty candidate_message)
    cand_alerts = [
        {
            "code": a.code,
            "severity": a.severity,
            "grade_level": a.grade_level,
            "message": a.candidate_message,
        }
        for a in alerts
        if a.candidate_message and a.code != "LOW_CONFIDENCE"
    ]

    return {
        "id": profile.id,
        "round_id": profile.round_id,
        "profile_code": profile.profile_code,
        "status": profile.status,
        "current_step": profile.current_step,
        "full_name": profile.full_name,
        "dob": profile.dob,
        "gender": profile.gender,
        "cccd": decrypt_pii(profile.cccd_encrypted) or "",
        "ethnicity": profile.ethnicity,
        "phone": decrypt_pii(profile.phone_encrypted) or "",
        "parent_phone": decrypt_pii(profile.parent_phone_encrypted) or "",
        "email": profile.email,
        "province_code": profile.province_code,
        "province_name": profile.province_name,
        "commune_code": profile.commune_code,
        "commune_name": profile.commune_name,
        "address_detail": profile.address_detail,
        "high_school_10_code": profile.high_school_10_code,
        "high_school_10_name": profile.high_school_10_name,
        "high_school_11_code": profile.high_school_11_code,
        "high_school_11_name": profile.high_school_11_name,
        "high_school_12_code": profile.high_school_12_code,
        "high_school_12_name": profile.high_school_12_name,
        "priority_area": profile.priority_area,
        "priority_group": profile.priority_group,
        "graduation_year": profile.graduation_year,
        "conduct_10": profile.conduct_10,
        "conduct_11": profile.conduct_11,
        "conduct_12": profile.conduct_12,
        "declaration_accepted": profile.declaration_accepted,
        "admission_confirmed": profile.admission_confirmed,
        "admitted_major_code": profile.admitted_major_code,
        "admitted_major_name": (majors_info.get(profile.admitted_major_code) or {}).get("name") if profile.admitted_major_code else None,
        "admitted_combo_code": profile.admitted_combo_code,
        "admitted_score": profile.admitted_score,
        "reviewer_note": profile.reviewer_note,
        "submitted_at": profile.submitted_at.isoformat() if profile.submitted_at else None,
        "documents": doc_items,
        "scores": score_items,
        "subject_averages": avgs,
        "wishes": wish_items,
        "alerts": cand_alerts,
        "proofs": [
            {
                "id": p.id,
                "proof_type": p.proof_type,
                "file_name": p.file_name,
                "object_key": p.object_key,
                "file_url": storage_service.presign_download(p.object_key, expires_sec=300),
            }
            for p in proofs
        ],
    }


@router.get("/profile")
async def get_my_profile(ctx: CurrentUserContext = Depends(get_current_user_context), db: AsyncSession = Depends(get_db)):
    profile = await _get_or_create_profile(db, ctx)
    await db.commit()
    return await _serialize_candidate_profile(db, profile)


@router.put("/profile")
async def update_my_profile(
    payload: ProfileDraftUpdate,
    ctx: CurrentUserContext = Depends(get_current_user_context),
    db: AsyncSession = Depends(get_db),
):
    profile = await _get_or_create_profile(db, ctx)
    rnd = (await db.execute(select(AdmissionRound).where(AdmissionRound.id == profile.round_id))).scalar_one()
    if profile.status not in ("DRAFT", "SUBMITTED", "NEED_UPDATE"):
        raise HTTPException(status_code=400, detail="Hồ sơ đang ở trạng thái không cho phép chỉnh sửa")
    if profile.status != "DRAFT" and (rnd.is_locked or rnd.status != "OPEN"):
        raise HTTPException(status_code=400, detail="Đợt tuyển sinh đã khóa chỉnh sửa")

    simple_fields = [
        "current_step", "dob", "gender", "ethnicity", "email",
        "province_code", "province_name", "commune_code", "commune_name", "address_detail",
        "high_school_10_code", "high_school_10_name",
        "high_school_11_code", "high_school_11_name",
        "high_school_12_code", "high_school_12_name",
        "priority_area", "priority_group", "graduation_year",
        "conduct_10", "conduct_11", "conduct_12", "declaration_accepted",
    ]
    for f in simple_fields:
        val = getattr(payload, f)
        if val is not None:
            setattr(profile, f, val)

    if payload.full_name is not None:
        profile.full_name = payload.full_name.strip()
        profile.full_name_unaccent = remove_accents(profile.full_name)

    # Auto-derive priority_area from high_school_12_code if found in catalog
    if payload.high_school_12_code:
        hs = (await db.execute(select(HighSchool).where(HighSchool.code == payload.high_school_12_code))).scalar_one_or_none()
        if hs:
            profile.priority_area = hs.priority_area
            profile.high_school_12_name = hs.name

    if payload.cccd is not None:
        clean_cccd = payload.cccd.strip()
        if clean_cccd:
            chash = hash_lookup(clean_cccd)
            dup = (
                await db.execute(
                    select(AdmissionProfile).where(
                        AdmissionProfile.round_id == profile.round_id,
                        AdmissionProfile.cccd_hash == chash,
                        AdmissionProfile.id != profile.id,
                    )
                )
            ).scalar_one_or_none()
            if dup:
                raise HTTPException(status_code=400, detail="Số CCCD này đã có hồ sơ trong đợt tuyển sinh hiện tại")
            profile.cccd_encrypted = encrypt_pii(clean_cccd)
            profile.cccd_hash = chash

    if payload.phone is not None:
        profile.phone_encrypted = encrypt_pii(payload.phone.strip()) if payload.phone.strip() else None
    if payload.parent_phone is not None:
        profile.parent_phone_encrypted = encrypt_pii(payload.parent_phone.strip()) if payload.parent_phone.strip() else None

    if payload.wishes is not None:
        if len(payload.wishes) > rnd.max_wishes:
            raise HTTPException(status_code=400, detail=f"Tối đa {rnd.max_wishes} nguyện vọng")
        await db.execute(delete(ApplicationWish).where(ApplicationWish.profile_id == profile.id))
        for idx, w in enumerate(payload.wishes, start=1):
            db.add(
                ApplicationWish(
                    profile_id=profile.id,
                    priority_order=idx,
                    major_code=w.major_code,
                    combo_code=w.combo_code,
                )
            )
        await db.flush()

    if payload.proofs is not None:
        await db.execute(delete(PriorityProof).where(PriorityProof.profile_id == profile.id))
        for p in payload.proofs:
            db.add(
                PriorityProof(
                    profile_id=profile.id,
                    proof_type=p.proof_type,
                    file_name=p.file_name,
                    object_key=p.object_key,
                )
            )

    await _recompute_wishes(db, profile)
    await recompute_profile_alerts(db, profile)
    await db.commit()
    return await _serialize_candidate_profile(db, profile)


@router.post("/uploads/presign")
async def presign_upload(payload: PresignRequest, ctx: CurrentUserContext = Depends(get_current_user_context)):
    allowed = {"image/jpeg", "image/png", "image/webp", "application/pdf"}
    if payload.content_type not in allowed:
        raise HTTPException(status_code=400, detail="Chỉ hỗ trợ ảnh JPG, PNG, WebP hoặc tệp PDF")
    ext = payload.file_name.rsplit(".", 1)[-1].lower() if "." in payload.file_name else "jpg"
    if ext not in ("jpg", "jpeg", "png", "webp", "pdf"):
        ext = "jpg"
    key = f"uploads/user_{ctx.user.id}/{payload.kind}_{payload.grade_level or 0}_{uuid.uuid4().hex[:10]}.{ext}"
    return storage_service.presign_upload(key, content_type=payload.content_type, expires_sec=300)


@router.post("/transcripts")
async def enqueue_transcript_job(
    payload: RegisterTranscriptRequest,
    ctx: CurrentUserContext = Depends(get_current_user_context),
    db: AsyncSession = Depends(get_db),
):
    if payload.grade_level not in (10, 11, 12):
        raise HTTPException(status_code=400, detail="Khối lớp phải là 10, 11 hoặc 12")
    if not storage_service.exists(payload.object_key):
        raise HTTPException(status_code=400, detail="Tệp ảnh chưa được tải lên thành công")

    profile = await _get_or_create_profile(db, ctx)

    # Replace existing doc for this grade
    await db.execute(
        delete(TranscriptDocument).where(
            TranscriptDocument.profile_id == profile.id,
            TranscriptDocument.grade_level == payload.grade_level,
        )
    )
    doc = TranscriptDocument(
        profile_id=profile.id,
        grade_level=payload.grade_level,
        object_key=payload.object_key,
        manual_entry=False,
    )
    db.add(doc)
    await db.flush()

    job = OcrJob(document_id=doc.id, status="queued")
    db.add(job)
    await db.commit()

    # Dispatch to Redis/arq if configured, else background asyncio task
    if settings.REDIS_URL:
        try:
            from arq import create_pool
            from arq.connections import RedisSettings

            pool = await create_pool(RedisSettings.from_dsn(settings.REDIS_URL))
            await pool.enqueue_job("run_ocr_task", job.id)
            await pool.close()
        except Exception:
            asyncio.create_task(process_ocr_job(job.id))
    else:
        asyncio.create_task(process_ocr_job(job.id))

    return {"job_id": job.id, "document_id": doc.id, "status": job.status}


@router.post("/transcripts/manual")
async def enable_manual_transcript(
    grade_level: int,
    ctx: CurrentUserContext = Depends(get_current_user_context),
    db: AsyncSession = Depends(get_db),
):
    if grade_level not in (10, 11, 12):
        raise HTTPException(status_code=400, detail="Khối lớp phải là 10, 11 hoặc 12")
    profile = await _get_or_create_profile(db, ctx)

    doc = (
        await db.execute(
            select(TranscriptDocument).where(
                TranscriptDocument.profile_id == profile.id,
                TranscriptDocument.grade_level == grade_level,
            )
        )
    ).scalar_one_or_none()
    if not doc:
        doc = TranscriptDocument(
            profile_id=profile.id,
            grade_level=grade_level,
            object_key="",
            manual_entry=True,
        )
        db.add(doc)
        await db.flush()
    else:
        doc.manual_entry = True

    existing = {
        s.subject_code
        for s in (
            await db.execute(
                select(TranscriptScore).where(
                    TranscriptScore.profile_id == profile.id,
                    TranscriptScore.grade_level == grade_level,
                )
            )
        ).scalars().all()
    }
    for scode in SUBJECT_ORDER:
        if scode not in existing:
            db.add(
                TranscriptScore(
                    profile_id=profile.id,
                    document_id=doc.id,
                    grade_level=grade_level,
                    subject_code=scode,
                    raw_name=SUBJECT_DISPLAY_NAMES[scode],
                    conf=1.0,
                    is_edited=True,
                )
            )
    await db.commit()
    return await _serialize_candidate_profile(db, profile)


@router.get("/transcripts/{job_id}/status")
async def get_transcript_job_status(
    job_id: int,
    ctx: CurrentUserContext = Depends(get_current_user_context),
    db: AsyncSession = Depends(get_db),
):
    job = (await db.execute(select(OcrJob).where(OcrJob.id == job_id))).scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=404, detail="Không tìm thấy tiến trình đọc học bạ")
    doc = (await db.execute(select(TranscriptDocument).where(TranscriptDocument.id == job.document_id))).scalar_one()
    prof = (await db.execute(select(AdmissionProfile).where(AdmissionProfile.id == doc.profile_id))).scalar_one()
    if prof.user_id != ctx.user.id:
        raise HTTPException(status_code=403, detail="Không có quyền truy cập")
    return {
        "job_id": job.id,
        "status": job.status,
        "grade_level": doc.grade_level,
        "error_msg": job.error_msg,
    }


@router.get("/transcripts/{job_id}/events")
async def stream_transcript_job_events(
    job_id: int,
    ctx: CurrentUserContext = Depends(get_current_user_context),
    db: AsyncSession = Depends(get_db),
):
    job = (await db.execute(select(OcrJob).where(OcrJob.id == job_id))).scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=404, detail="Không tìm thấy tiến trình")
    doc = (await db.execute(select(TranscriptDocument).where(TranscriptDocument.id == job.document_id))).scalar_one()
    prof = (await db.execute(select(AdmissionProfile).where(AdmissionProfile.id == doc.profile_id))).scalar_one()
    if prof.user_id != ctx.user.id:
        raise HTTPException(status_code=403, detail="Không có quyền truy cập")

    async def event_gen():
        for _ in range(40):
            async with AsyncSessionLocal() as sdb:
                j = (await sdb.execute(select(OcrJob).where(OcrJob.id == job_id))).scalar_one()
                payload = {"job_id": j.id, "status": j.status, "grade_level": doc.grade_level}
                yield f"data: {json.dumps(payload)}\n\n"
                if j.status in ("done", "failed"):
                    break
            await asyncio.sleep(0.5)

    return StreamingResponse(event_gen(), media_type="text/event-stream")


@router.put("/scores")
async def update_candidate_scores(
    payload: BulkScoreUpdate,
    ctx: CurrentUserContext = Depends(get_current_user_context),
    db: AsyncSession = Depends(get_db),
):
    profile = await _get_or_create_profile(db, ctx)
    if profile.status not in ("DRAFT", "SUBMITTED", "NEED_UPDATE"):
        raise HTTPException(status_code=400, detail="Hồ sơ hiện không cho phép chỉnh sửa điểm")

    for item in payload.items:
        for val in (item.hk1, item.hk2, item.cn):
            if val is not None and (val < 0 or val > 10):
                raise HTTPException(status_code=400, detail=f"Điểm môn {item.subject_code} phải nằm trong khoảng 0 đến 10")

        sc = (
            await db.execute(
                select(TranscriptScore).where(
                    TranscriptScore.profile_id == profile.id,
                    TranscriptScore.grade_level == item.grade_level,
                    TranscriptScore.subject_code == item.subject_code,
                )
            )
        ).scalar_one_or_none()
        if not sc:
            sc = TranscriptScore(
                profile_id=profile.id,
                grade_level=item.grade_level,
                subject_code=item.subject_code,
                raw_name=SUBJECT_DISPLAY_NAMES.get(item.subject_code, item.subject_code),
            )
            db.add(sc)

        if item.hk1 is not None:
            sc.confirmed_hk1 = item.hk1
        if item.hk2 is not None:
            sc.confirmed_hk2 = item.hk2
        sc.confirmed_cn = item.cn
        if sc.ocr_cn is None or (item.cn is not None and abs(item.cn - sc.ocr_cn) > 0.01):
            sc.is_edited = True
        else:
            sc.is_edited = False

    await db.flush()
    await _recompute_wishes(db, profile)
    await recompute_profile_alerts(db, profile)
    await db.commit()
    return await _serialize_candidate_profile(db, profile)


async def _verify_turnstile(token: str) -> bool:
    if settings.APP_ENV in ("development", "test"):
        return bool(token)
    async with httpx.AsyncClient(timeout=5.0) as client:
        r = await client.post(
            "https://challenges.cloudflare.com/turnstile/v0/siteverify",
            data={"secret": settings.TURNSTILE_SECRET_KEY, "response": token},
        )
        return bool(r.json().get("success", False))


@router.post("/submit")
async def submit_profile(
    payload: SubmitProfileRequest,
    request: Request,
    ctx: CurrentUserContext = Depends(get_current_user_context),
    db: AsyncSession = Depends(get_db),
):
    profile = await _get_or_create_profile(db, ctx)
    rnd = (await db.execute(select(AdmissionRound).where(AdmissionRound.id == profile.round_id))).scalar_one()
    if rnd.is_locked or rnd.status != "OPEN":
        raise HTTPException(status_code=400, detail="Đợt tuyển sinh đã đóng, không thể nộp hồ sơ")
    if not payload.declaration_accepted:
        raise HTTPException(status_code=400, detail="Bạn cần xác nhận cam đoan thông tin trung thực trước khi nộp")
    if not await _verify_turnstile(payload.turnstile_token or "dev-pass"):
        raise HTTPException(status_code=400, detail="Xác minh bảo mật chưa thành công")

    if not profile.full_name or not profile.cccd_encrypted:
        raise HTTPException(status_code=400, detail="Vui lòng điền đầy đủ Họ tên và CCCD ở Bước 1")

    docs = (
        await db.execute(select(TranscriptDocument).where(TranscriptDocument.profile_id == profile.id))
    ).scalars().all()
    uploaded_grades = {d.grade_level for d in docs if d.object_key and not d.manual_entry}
    if uploaded_grades != {10, 11, 12}:
        raise HTTPException(status_code=400, detail="Bạn cần tải đầy đủ ảnh học bạ 3 lớp (Lớp 10, Lớp 11, Lớp 12) trước khi nộp")

    wishes = await _recompute_wishes(db, profile)
    if not wishes:
        raise HTTPException(status_code=400, detail="Bạn cần chọn ít nhất 1 nguyện vọng ngành xét tuyển")

    invalid_wishes = [w for w in wishes if w.total_score is None]
    if invalid_wishes:
        bad = invalid_wishes[0]
        raise HTTPException(
            status_code=400,
            detail=(
                f"Nguyện vọng {bad.priority_order} ({bad.major_code}) đang chọn tổ hợp {bad.combo_code} "
                "nhưng bảng điểm của bạn không có đủ 3 môn thuộc tổ hợp này. "
                "Vui lòng quay lại Bước 3 chọn tổ hợp hợp lệ rồi nộp lại."
            ),
        )

    # Assign unique MDA26-XXXXXX code from PostgreSQL sequence (or fallback counter)
    if not profile.profile_code:
        yy = str(rnd.year)[-2:]
        if settings.is_postgres:
            try:
                seq_val = (await db.execute(text("SELECT nextval('mda_profile_seq_2026')"))).scalar() or 1
                profile.profile_code = f"MDA{yy}-{int(seq_val):06d}"
            except Exception:
                pass
        if not profile.profile_code:
            count = (
                await db.execute(
                    select(func.count(AdmissionProfile.id)).where(AdmissionProfile.profile_code.isnot(None))
                )
            ).scalar() or 0
            seq = count + 1
            while True:
                candidate_code = f"MDA{yy}-{seq:06d}"
                exists = (await db.execute(select(AdmissionProfile.id).where(AdmissionProfile.profile_code == candidate_code))).scalar_one_or_none()
                if not exists:
                    profile.profile_code = candidate_code
                    break
                seq += 1

    profile.declaration_accepted = True
    profile.status = "SUBMITTED"
    profile.current_step = 5
    profile.submitted_at = datetime.now(timezone.utc)
    await recompute_profile_alerts(db, profile)

    if profile.email:
        await send_notification(
            db,
            user_id=ctx.user.id,
            profile_id=profile.id,
            channel="EMAIL",
            recipient=profile.email,
            template_code="SUBMIT_CONFIRM",
            variables={"ho_ten": profile.full_name, "ma_ho_so": profile.profile_code, "ly_do": ""},
        )

    await write_audit_log(
        db,
        actor_id=ctx.user.id,
        actor_email=ctx.user.email or "",
        action="SUBMIT_PROFILE",
        resource_type="admission_profile",
        resource_id=profile.profile_code,
        request=request,
    )
    await db.commit()
    from app.core.cache import cache_service

    await cache_service.delete_prefix("staff:")
    return await _serialize_candidate_profile(db, profile)


@router.post("/confirm-admission")
async def confirm_admission(ctx: CurrentUserContext = Depends(get_current_user_context), db: AsyncSession = Depends(get_db)):
    profile = await _get_or_create_profile(db, ctx)
    if profile.status != "ADMITTED":
        raise HTTPException(status_code=400, detail="Hồ sơ chưa ở trạng thái trúng tuyển sơ tuyển")
    profile.admission_confirmed = True
    profile.status = "CONFIRMED"
    await db.commit()
    return await _serialize_candidate_profile(db, profile)


@router.get("/profile/pdf")
async def download_registration_pdf(ctx: CurrentUserContext = Depends(get_current_user_context), db: AsyncSession = Depends(get_db)):
    profile = await _get_or_create_profile(db, ctx)
    wishes = (
        await db.execute(select(ApplicationWish).where(ApplicationWish.profile_id == profile.id).order_by(ApplicationWish.priority_order))
    ).scalars().all()
    majors = (await db.execute(select(Major))).scalars().all()
    m_names = {m.code: m.name for m in majors}
    pdf_bytes = generate_registration_pdf(profile, wishes, m_names)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="Phieu_DKXT_{profile.profile_code or "nhap"}.pdf"'},
    )


@router.get("/profile/admission-letter")
async def download_admission_letter(ctx: CurrentUserContext = Depends(get_current_user_context), db: AsyncSession = Depends(get_db)):
    profile = await _get_or_create_profile(db, ctx)
    if profile.status not in ("ADMITTED", "CONFIRMED") or not profile.admitted_major_code:
        raise HTTPException(status_code=400, detail="Chưa có kết quả trúng tuyển")
    m = (await db.execute(select(Major).where(Major.code == profile.admitted_major_code))).scalar_one_or_none()
    pdf_bytes = generate_admission_letter_pdf(profile, m.name if m else profile.admitted_major_code)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="Giay_Bao_{profile.profile_code}.pdf"'},
    )


@router.get("/tickets")
async def list_my_tickets(ctx: CurrentUserContext = Depends(get_current_user_context), db: AsyncSession = Depends(get_db)):
    tickets = (
        await db.execute(select(SupportTicket).where(SupportTicket.user_id == ctx.user.id).order_by(SupportTicket.id.desc()))
    ).scalars().all()
    out = []
    for t in tickets:
        msgs = (
            await db.execute(select(TicketMessage).where(TicketMessage.ticket_id == t.id).order_by(TicketMessage.id))
        ).scalars().all()
        out.append(
            {
                "id": t.id,
                "subject": t.subject,
                "status": t.status,
                "created_at": t.created_at.isoformat(),
                "messages": [
                    {"id": m.id, "sender_role": m.sender_role, "content": m.content, "created_at": m.created_at.isoformat()}
                    for m in msgs
                ],
            }
        )
    return {"items": out}


@router.post("/tickets")
async def create_ticket(payload: TicketCreateRequest, ctx: CurrentUserContext = Depends(get_current_user_context), db: AsyncSession = Depends(get_db)):
    prof = (
        await db.execute(select(AdmissionProfile).where(AdmissionProfile.user_id == ctx.user.id).order_by(AdmissionProfile.id.desc()))
    ).scalars().first()
    ticket = SupportTicket(
        user_id=ctx.user.id,
        profile_id=prof.id if prof else None,
        subject=payload.subject.strip()[:255],
        status="OPEN",
    )
    db.add(ticket)
    await db.flush()
    db.add(
        TicketMessage(
            ticket_id=ticket.id,
            sender_id=ctx.user.id,
            sender_role="CANDIDATE",
            content=payload.content.strip(),
        )
    )
    await db.commit()
    return {"id": ticket.id, "status": ticket.status, "message": "Đã gửi câu hỏi tới cán bộ hỗ trợ"}
