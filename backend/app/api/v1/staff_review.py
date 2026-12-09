import asyncio
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request
from pydantic import BaseModel
from sqlalchemy import and_, delete, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import write_audit_log
from app.core.cache import cache_service, get_cached_majors_info
from app.core.config import settings
from app.core.rbac import CurrentUserContext, require, require_staff
from app.core.security import decrypt_pii, hash_lookup, mask_cccd, mask_phone
from app.core.storage import storage_service
from app.core.vn_text import remove_accents
from app.db.session import AsyncSessionLocal, get_db
from app.models.admission import (
    AdmissionProfile,
    ApplicationWish,
    ReviewAction,
    ReviewAssignment,
    TranscriptDocument,
    TranscriptScore,
    VerificationAlert,
)
from app.models.auth import Role, User, UserRole, UserScope
from app.models.catalog import AdmissionRound, Faculty, Major
from app.ocr.subject_mapping import SUBJECT_DISPLAY_NAMES
from app.services.notification_service import send_notification

router = APIRouter(prefix="/staff", tags=["Staff Review"])

# In-process lock for SQLite concurrency safety when simulating row-level SKIP LOCKED locally
_SQLITE_CLAIM_LOCK = asyncio.Lock()


class ReviewActionRequest(BaseModel):
    action: str  # APPROVE | NEED_UPDATE | PROPOSE_REJECT | REJECT
    reason: str = ""


class AutoAssignRequest(BaseModel):
    sla_hours: int = 48
    round_id: Optional[int] = None


class ReassignRequest(BaseModel):
    profile_id: int
    reviewer_id: Optional[int] = None


class QuotaItem(BaseModel):
    major_code: str
    quota: int


class UpdateQuotasRequest(BaseModel):
    items: list[QuotaItem]


class PublishAdmissionRequest(BaseModel):
    round_id: Optional[int] = None
    confirm_code: str = "PUBLISH"


async def _get_scoped_major_codes(db: AsyncSession, ctx: CurrentUserContext) -> Optional[set[str]]:
    """Return None if ALL access, or set of allowed major_codes based on user_scopes."""
    if ctx.has_role("SUPER_ADMIN", "ADMISSION_MANAGER", "AUDITOR", "SUPPORT"):
        return None
    for stype, sval in ctx.scopes:
        if stype == "ALL":
            return None
    allowed: set[str] = set()
    faculty_codes = [sval for stype, sval in ctx.scopes if stype == "FACULTY"]
    major_codes = [sval for stype, sval in ctx.scopes if stype == "MAJOR"]
    allowed.update(major_codes)
    if faculty_codes:
        res = await db.execute(
            select(Major.code).join(Faculty, Major.faculty_id == Faculty.id).where(Faculty.code.in_(faculty_codes))
        )
        allowed.update(r[0] for r in res.all())
    return allowed


def _profile_in_scope(wishes: list[ApplicationWish], allowed_majors: Optional[set[str]]) -> bool:
    if allowed_majors is None:
        return True
    if not wishes:
        return False
    return any(w.major_code in allowed_majors for w in wishes)


@router.get("/overview")
async def get_overview(
    round_id: Optional[int] = None,
    ctx: CurrentUserContext = Depends(require("view_analytics")),
    db: AsyncSession = Depends(get_db),
):
    allowed_majors = await _get_scoped_major_codes(db, ctx)
    scope_key = "all" if allowed_majors is None else f"u:{ctx.user.id}"
    cache_key = f"staff:overview:{round_id or 0}:{scope_key}"
    cached = await cache_service.get_json(cache_key)
    if cached is not None:
        return cached

    if not round_id:
        rnd = (await db.execute(select(AdmissionRound.id).order_by(AdmissionRound.id.desc()))).scalar()
        round_id = rnd

    stmt = select(AdmissionProfile.id, AdmissionProfile.status, AdmissionProfile.submitted_at, AdmissionProfile.created_at)
    if round_id:
        stmt = stmt.where(AdmissionProfile.round_id == round_id)
    profiles = (await db.execute(stmt)).all()
    prof_ids = [r[0] for r in profiles]

    wishes_by_prof: dict[int, list[tuple[str, int]]] = {}
    if prof_ids:
        wish_rows = (
            await db.execute(
                select(ApplicationWish.profile_id, ApplicationWish.major_code, ApplicationWish.priority_order)
                .where(ApplicationWish.profile_id.in_(prof_ids))
            )
        ).all()
        for pid, mcode, porder in wish_rows:
            wishes_by_prof.setdefault(pid, []).append((mcode, porder))

    def _in_scope_lite(pid: int) -> bool:
        if allowed_majors is None:
            return True
        pw = wishes_by_prof.get(pid, [])
        return any(mc in allowed_majors for mc, _ in pw)

    scoped_profiles = [r for r in profiles if _in_scope_lite(r[0])]
    scoped_ids = [r[0] for r in scoped_profiles]

    by_status: dict[str, int] = {}
    daily: dict[str, int] = {}
    for _, st, sub_at, cr_at in scoped_profiles:
        by_status[st] = by_status.get(st, 0) + 1
        dt = sub_at or cr_at
        day_key = dt.strftime("%Y-%m-%d") if dt else "N/A"
        daily[day_key] = daily.get(day_key, 0) + 1

    red_alerts = 0
    yellow_alerts = 0
    total_cells = 0
    edited_cells = 0
    if scoped_ids:
        alert_counts = (
            await db.execute(
                select(VerificationAlert.severity, func.count(VerificationAlert.id))
                .where(
                    VerificationAlert.profile_id.in_(scoped_ids),
                    VerificationAlert.is_resolved == False,  # noqa: E712
                )
                .group_by(VerificationAlert.severity)
            )
        ).all()
        for sev, cnt in alert_counts:
            if sev == "RED":
                red_alerts = cnt
            elif sev == "YELLOW":
                yellow_alerts = cnt

        total_cells = (
            await db.execute(select(func.count(TranscriptScore.id)).where(TranscriptScore.profile_id.in_(scoped_ids)))
        ).scalar() or 0
        edited_cells = (
            await db.execute(
                select(func.count(TranscriptScore.id)).where(
                    TranscriptScore.profile_id.in_(scoped_ids),
                    TranscriptScore.is_edited == True,  # noqa: E712
                )
            )
        ).scalar() or 0

    majors_info = await get_cached_majors_info(db)
    nv1_counts: dict[str, int] = {}
    for pid in scoped_ids:
        for mc, porder in wishes_by_prof.get(pid, []):
            if porder == 1:
                nv1_counts[mc] = nv1_counts.get(mc, 0) + 1
    top_nv1 = sorted(
        [
            {"major_code": mc, "major_name": (majors_info.get(mc) or {}).get("name", mc), "count": c}
            for mc, c in nv1_counts.items()
        ],
        key=lambda x: -x["count"],
    )[:8]

    actions_rows = (
        await db.execute(
            select(User.full_name, ReviewAction.action, func.count(ReviewAction.id))
            .join(User, ReviewAction.actor_id == User.id)
            .group_by(User.full_name, ReviewAction.action)
        )
    ).all()
    rev_prog: dict[str, dict[str, int]] = {}
    for fname, act, cnt in actions_rows:
        rev_prog.setdefault(fname, {"approved": 0, "need_update": 0, "rejected": 0})
        if act == "APPROVE":
            rev_prog[fname]["approved"] += cnt
        elif act == "NEED_UPDATE":
            rev_prog[fname]["need_update"] += cnt
        elif act in ("PROPOSE_REJECT", "REJECT"):
            rev_prog[fname]["rejected"] += cnt

    human_correction_rate = round((edited_cells / total_cells * 100.0), 2) if total_cells else 0.0

    result = {
        "total_profiles": len(scoped_profiles),
        "by_status": by_status,
        "red_alerts": red_alerts,
        "yellow_alerts": yellow_alerts,
        "human_correction_rate": human_correction_rate,
        "edited_cells": edited_cells,
        "total_extracted_cells": total_cells,
        "daily_submissions": [{"date": k, "count": v} for k, v in sorted(daily.items())],
        "top_nv1_majors": top_nv1,
        "reviewer_progress": [{"name": k, **v} for k, v in rev_prog.items()],
    }
    await cache_service.set_json(cache_key, result, ttl_seconds=15)
    return result


@router.get("/queue")
async def get_review_queue(
    scope: str = Query("queue"),  # queue (chờ duyệt + tài khoản mới tải ảnh) | all (tất cả trạng thái)
    ctx: CurrentUserContext = Depends(require("review_approve_update")),
    db: AsyncSession = Depends(get_db),
):
    now = datetime.now(timezone.utc)
    allowed_majors = await _get_scoped_major_codes(db, ctx)
    scope_key = "all" if allowed_majors is None else f"u:{ctx.user.id}"
    cache_key = f"staff:queue:{scope}:{scope_key}:{ctx.user.id}"
    cached = await cache_service.get_json(cache_key)
    if cached is not None:
        return cached

    doc_counts_rows = (
        await db.execute(
            select(TranscriptDocument.profile_id, func.count(TranscriptDocument.id))
            .where(TranscriptDocument.manual_entry == False)  # noqa: E712
            .group_by(TranscriptDocument.profile_id)
        )
    ).all()
    doc_counts = {pid: int(cnt) for pid, cnt in doc_counts_rows}

    stmt = select(
        AdmissionProfile.id,
        AdmissionProfile.profile_code,
        AdmissionProfile.full_name,
        AdmissionProfile.status,
        AdmissionProfile.submitted_at,
        AdmissionProfile.created_at,
    )
    if scope != "all":
        doc_prof_ids = [pid for pid, cnt in doc_counts.items() if cnt > 0]
        if doc_prof_ids:
            stmt = stmt.where(
                or_(
                    AdmissionProfile.status.in_(["SUBMITTED", "REVIEWING", "PROPOSE_REJECT"]),
                    and_(AdmissionProfile.status == "DRAFT", AdmissionProfile.id.in_(doc_prof_ids)),
                )
            )
        else:
            stmt = stmt.where(AdmissionProfile.status.in_(["SUBMITTED", "REVIEWING", "PROPOSE_REJECT"]))
    profiles = (await db.execute(stmt.order_by(AdmissionProfile.id.desc()))).all()
    prof_ids = [r[0] for r in profiles]

    wishes_by_prof: dict[int, list[tuple[str, float, int]]] = {}
    alerts_by_prof: dict[int, tuple[int, int]] = {}
    claims: dict[int, tuple[int, Optional[datetime]]] = {}
    if prof_ids:
        wish_rows = (
            await db.execute(
                select(
                    ApplicationWish.profile_id,
                    ApplicationWish.major_code,
                    ApplicationWish.total_score,
                    ApplicationWish.priority_order,
                )
                .where(ApplicationWish.profile_id.in_(prof_ids))
                .order_by(ApplicationWish.priority_order)
            )
        ).all()
        for pid, mc, tscore, porder in wish_rows:
            wishes_by_prof.setdefault(pid, []).append((mc, float(tscore or 0.0), porder))

        alert_rows = (
            await db.execute(
                select(VerificationAlert.profile_id, VerificationAlert.severity, func.count(VerificationAlert.id))
                .where(VerificationAlert.profile_id.in_(prof_ids))
                .group_by(VerificationAlert.profile_id, VerificationAlert.severity)
            )
        ).all()
        for pid, sev, cnt in alert_rows:
            r_cnt, y_cnt = alerts_by_prof.get(pid, (0, 0))
            if sev == "RED":
                r_cnt += int(cnt)
            elif sev == "YELLOW":
                y_cnt += int(cnt)
            alerts_by_prof[pid] = (r_cnt, y_cnt)

        claim_rows = (
            await db.execute(
                select(ReviewAssignment.profile_id, ReviewAssignment.reviewer_id, ReviewAssignment.expires_at)
                .where(
                    ReviewAssignment.profile_id.in_(prof_ids),
                    ReviewAssignment.expires_at >= now,
                )
            )
        ).all()
        for pid, rev_id, exp in claim_rows:
            claims[pid] = (rev_id, exp)

    items = []
    for pid, pcode, fname, st, sub_at, cr_at in profiles:
        pwishes = wishes_by_prof.get(pid, [])
        if allowed_majors is not None and not any(mc in allowed_majors for mc, _, _ in pwishes):
            continue
        dcnt = doc_counts.get(pid, 0)
        if scope == "all" and st == "DRAFT" and dcnt == 0 and not pwishes:
            continue
        red, yellow = alerts_by_prof.get(pid, (0, 0))
        claim = claims.get(pid)
        items.append(
            {
                "id": pid,
                "profile_code": pcode,
                "full_name": fname or "Chưa cập nhật họ tên",
                "status": st,
                "doc_count": dcnt,
                "submitted_at": (sub_at or cr_at).isoformat() if (sub_at or cr_at) else None,
                "nv1_major": pwishes[0][0] if pwishes else "",
                "nv1_score": pwishes[0][1] if pwishes else 0,
                "red_alerts": red,
                "yellow_alerts": yellow,
                "risk_score": red * 10 + yellow,
                "claimed_by_me": bool(claim and claim[0] == ctx.user.id),
                "is_claimed": bool(claim),
                "expires_at": claim[1].isoformat() if claim and claim[1] else None,
            }
        )

    # Ưu tiên đưa hồ sơ mới tạo/mới tải ảnh hoặc có cảnh báo cao lên dễ nhìn thấy
    items.sort(key=lambda x: (0 if x["status"] in ("SUBMITTED", "REVIEWING", "PROPOSE_REJECT", "DRAFT") else 1, -x["id"]))
    result = {"items": items, "total": len(items)}
    await cache_service.set_json(cache_key, result, ttl_seconds=8)
    return result


@router.post("/queue/claim-next")
async def claim_next_profile(
    request: Request,
    ctx: CurrentUserContext = Depends(require("review_approve_update")),
    db: AsyncSession = Depends(get_db),
):
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(minutes=15)
    allowed_majors = await _get_scoped_major_codes(db, ctx)

    async def _try_claim() -> Optional[AdmissionProfile]:
        await db.execute(delete(ReviewAssignment).where(ReviewAssignment.expires_at < now))
        claimed_subq = select(ReviewAssignment.profile_id)
        stmt = (
            select(AdmissionProfile)
            .where(
                AdmissionProfile.status.in_(["SUBMITTED", "REVIEWING"]),
                ~AdmissionProfile.id.in_(claimed_subq),
            )
            .order_by(AdmissionProfile.submitted_at.asc(), AdmissionProfile.id.asc())
        )
        if settings.is_postgres:
            stmt = stmt.with_for_update(skip_locked=True)

        candidates = (await db.execute(stmt)).scalars().all()
        for prof in candidates:
            if allowed_majors is not None:
                pwishes = (
                    await db.execute(select(ApplicationWish).where(ApplicationWish.profile_id == prof.id))
                ).scalars().all()
                if not _profile_in_scope(pwishes, allowed_majors):
                    continue
            if prof.assigned_reviewer_id and prof.assigned_reviewer_id != ctx.user.id and not ctx.has_role("ADMISSION_MANAGER", "SUPER_ADMIN"):
                continue

            try:
                db.add(
                    ReviewAssignment(
                        profile_id=prof.id,
                        reviewer_id=ctx.user.id,
                        claimed_at=now,
                        expires_at=expires_at,
                        sla_due_at=prof.sla_due_at or (now + timedelta(hours=48)),
                    )
                )
                if prof.status == "SUBMITTED":
                    prof.status = "REVIEWING"
                await db.flush()
                return prof
            except IntegrityError:
                await db.rollback()
                continue
        return None

    if settings.is_postgres:
        claimed = await _try_claim()
    else:
        async with _SQLITE_CLAIM_LOCK:
            claimed = await _try_claim()

    if not claimed:
        await db.commit()
        return {"claimed": False, "profile_id": None, "message": "Hiện không còn hồ sơ chờ duyệt trong hàng đợi"}

    db.add(ReviewAction(profile_id=claimed.id, actor_id=ctx.user.id, action="CLAIM", reason="Nhận duyệt hồ sơ"))
    await write_audit_log(
        db,
        actor_id=ctx.user.id,
        actor_email=ctx.user.email or "",
        action="CLAIM_PROFILE",
        resource_type="admission_profile",
        resource_id=claimed.profile_code or str(claimed.id),
        request=request,
    )
    await db.commit()
    await cache_service.delete_prefix("staff:")
    return {
        "claimed": True,
        "profile_id": claimed.id,
        "profile_code": claimed.profile_code,
        "expires_at": expires_at.isoformat(),
    }


@router.post("/profiles/{profile_id}/heartbeat")
async def heartbeat_claim(
    profile_id: int,
    ctx: CurrentUserContext = Depends(require("review_approve_update")),
    db: AsyncSession = Depends(get_db),
):
    ra = (
        await db.execute(
            select(ReviewAssignment).where(
                ReviewAssignment.profile_id == profile_id,
                ReviewAssignment.reviewer_id == ctx.user.id,
            )
        )
    ).scalar_one_or_none()
    if not ra:
        raise HTTPException(status_code=404, detail="Bạn chưa giữ khóa hồ sơ này")
    ra.expires_at = datetime.now(timezone.utc) + timedelta(minutes=15)
    await db.commit()
    return {"expires_at": ra.expires_at.isoformat()}


@router.post("/profiles/{profile_id}/release")
async def release_claim(
    profile_id: int,
    ctx: CurrentUserContext = Depends(require("review_approve_update")),
    db: AsyncSession = Depends(get_db),
):
    await db.execute(
        delete(ReviewAssignment).where(
            ReviewAssignment.profile_id == profile_id,
            ReviewAssignment.reviewer_id == ctx.user.id,
        )
    )
    await db.commit()
    await cache_service.delete_prefix("staff:")
    return {"message": "Đã nhả khóa hồ sơ"}


async def _bg_write_view_audit(actor_id: int, actor_email: str, resource_id: str) -> None:
    try:
        async with AsyncSessionLocal() as adb:
            await write_audit_log(
                adb,
                actor_id=actor_id,
                actor_email=actor_email,
                action="VIEW_PROFILE_DETAIL",
                resource_type="admission_profile",
                resource_id=resource_id,
            )
            await adb.commit()
    except Exception:
        pass


@router.get("/profiles")
async def list_all_profiles(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    q: str = "",
    status: str = "",
    major_code: str = "",
    alert_code: str = "",
    round_id: Optional[int] = None,
    ctx: CurrentUserContext = Depends(require("view_profiles")),
    db: AsyncSession = Depends(get_db),
):
    allowed_majors = await _get_scoped_major_codes(db, ctx)
    is_support_only = ctx.has_role("SUPPORT") and not ctx.has_role("SUPER_ADMIN", "ADMISSION_MANAGER", "REVIEWER", "AUDITOR")
    scope_key = "all" if allowed_majors is None else f"u:{ctx.user.id}"
    can_cache = not q and not major_code and not alert_code
    cache_key = f"staff:profiles:{scope_key}:{int(is_support_only)}:{round_id or 0}:{status}:{page}:{page_size}"
    if can_cache:
        cached = await cache_service.get_json(cache_key)
        if cached is not None:
            return cached

    stmt = select(AdmissionProfile).order_by(AdmissionProfile.id.desc())
    if round_id:
        stmt = stmt.where(AdmissionProfile.round_id == round_id)
    if status:
        stmt = stmt.where(AdmissionProfile.status == status)
    profiles = (await db.execute(stmt)).scalars().all()
    prof_ids = [p.id for p in profiles]

    wishes_by_prof: dict[int, list[tuple[str, str, float, int]]] = {}
    alerts_by_prof: dict[int, list[tuple[str, str]]] = {}
    doc_counts: dict[int, int] = {}
    if prof_ids:
        wish_rows = (
            await db.execute(
                select(
                    ApplicationWish.profile_id,
                    ApplicationWish.major_code,
                    ApplicationWish.combo_code,
                    ApplicationWish.total_score,
                    ApplicationWish.priority_order,
                )
                .where(ApplicationWish.profile_id.in_(prof_ids))
                .order_by(ApplicationWish.priority_order)
            )
        ).all()
        for pid, mc, cc, tscore, porder in wish_rows:
            wishes_by_prof.setdefault(pid, []).append((mc, cc or "", float(tscore or 0.0), porder))

        alert_rows = (
            await db.execute(
                select(VerificationAlert.profile_id, VerificationAlert.code, VerificationAlert.severity)
                .where(VerificationAlert.profile_id.in_(prof_ids))
            )
        ).all()
        for pid, acode, asev in alert_rows:
            alerts_by_prof.setdefault(pid, []).append((acode, asev))

        doc_rows = (
            await db.execute(
                select(TranscriptDocument.profile_id, func.count(TranscriptDocument.id))
                .where(TranscriptDocument.profile_id.in_(prof_ids), TranscriptDocument.manual_entry == False)  # noqa: E712
                .group_by(TranscriptDocument.profile_id)
            )
        ).all()
        for pid, cnt in doc_rows:
            doc_counts[pid] = int(cnt)

    q_norm = remove_accents(q)
    q_hash = hash_lookup(q.strip()) if q.strip() else None

    filtered = []
    for p in profiles:
        pwishes = wishes_by_prof.get(p.id, [])
        if allowed_majors is not None and not any(mc in allowed_majors for mc, _, _, _ in pwishes):
            continue
        if major_code and not any(mc == major_code for mc, _, _, _ in pwishes):
            continue
        palerts = alerts_by_prof.get(p.id, [])
        if alert_code and not any(ac == alert_code for ac, _ in palerts):
            continue
        if q_norm:
            cccd_plain = decrypt_pii(p.cccd_encrypted) or ""
            phone_plain = decrypt_pii(p.phone_encrypted) or ""
            match = (
                q_norm in p.full_name_unaccent
                or (p.profile_code and q_norm in p.profile_code.lower())
                or (q_hash and p.cccd_hash == q_hash)
                or (q.strip() in cccd_plain)
                or (q.strip() in phone_plain)
            )
            if not match:
                continue

        cccd_plain = decrypt_pii(p.cccd_encrypted) or ""
        phone_plain = decrypt_pii(p.phone_encrypted) or ""
        filtered.append(
            {
                "id": p.id,
                "profile_code": p.profile_code,
                "full_name": p.full_name or "Chưa cập nhật họ tên",
                "cccd": mask_cccd(cccd_plain) if is_support_only else cccd_plain,
                "phone": mask_phone(phone_plain) if is_support_only else phone_plain,
                "email": p.email,
                "status": p.status,
                "doc_count": doc_counts.get(p.id, 0),
                "priority_area": p.priority_area,
                "nv1_major": pwishes[0][0] if pwishes else "",
                "nv1_combo": pwishes[0][1] if pwishes else "",
                "nv1_score": pwishes[0][2] if pwishes else 0.0,
                "red_alerts": sum(1 for _, sev in palerts if sev == "RED"),
                "yellow_alerts": sum(1 for _, sev in palerts if sev == "YELLOW"),
                "submitted_at": (p.submitted_at or p.created_at).isoformat() if (p.submitted_at or p.created_at) else None,
            }
        )

    total = len(filtered)
    start = (page - 1) * page_size
    res_payload = {
        "items": filtered[start : start + page_size],
        "total": total,
        "page": page,
        "page_size": page_size,
    }
    if can_cache:
        await cache_service.set_json(cache_key, res_payload, ttl_seconds=8)
    return res_payload


@router.get("/profiles/{profile_id}")
async def get_staff_profile_detail(
    profile_id: int,
    request: Request,
    background_tasks: BackgroundTasks,
    ctx: CurrentUserContext = Depends(require("view_profiles")),
    db: AsyncSession = Depends(get_db),
):
    prof = (await db.execute(select(AdmissionProfile).where(AdmissionProfile.id == profile_id))).scalar_one_or_none()
    if not prof:
        raise HTTPException(status_code=404, detail="Không tìm thấy hồ sơ")

    wishes = (
        await db.execute(select(ApplicationWish).where(ApplicationWish.profile_id == prof.id).order_by(ApplicationWish.priority_order))
    ).scalars().all()
    allowed_majors = await _get_scoped_major_codes(db, ctx)
    if not _profile_in_scope(wishes, allowed_majors):
        raise HTTPException(status_code=403, detail="Hồ sơ nằm ngoài phạm vi ngành/khoa bạn phụ trách")

    can_view_images = ctx.has_permission("view_transcript_image")
    is_support_only = not can_view_images

    docs = (
        await db.execute(select(TranscriptDocument).where(TranscriptDocument.profile_id == prof.id).order_by(TranscriptDocument.grade_level))
    ).scalars().all()
    scores = (await db.execute(select(TranscriptScore).where(TranscriptScore.profile_id == prof.id))).scalars().all()
    alerts = (await db.execute(select(VerificationAlert).where(VerificationAlert.profile_id == prof.id))).scalars().all()
    actions = (
        await db.execute(
            select(ReviewAction, User.full_name)
            .join(User, ReviewAction.actor_id == User.id)
            .where(ReviewAction.profile_id == prof.id)
            .order_by(ReviewAction.created_at.desc())
        )
    ).all()
    majors_info = await get_cached_majors_info(db)

    cccd_plain = decrypt_pii(prof.cccd_encrypted) or ""
    phone_plain = decrypt_pii(prof.phone_encrypted) or ""

    if settings.is_postgres:
        background_tasks.add_task(_bg_write_view_audit, ctx.user.id, ctx.user.email or "", prof.profile_code or str(prof.id))
    else:
        await write_audit_log(
            db,
            actor_id=ctx.user.id,
            actor_email=ctx.user.email or "",
            action="VIEW_PROFILE_DETAIL",
            resource_type="admission_profile",
            resource_id=prof.profile_code or str(prof.id),
            request=request,
        )
        await db.commit()

    return {
        "id": prof.id,
        "profile_code": prof.profile_code,
        "status": prof.status,
        "full_name": prof.full_name,
        "dob": prof.dob,
        "gender": prof.gender,
        "cccd": mask_cccd(cccd_plain) if is_support_only else cccd_plain,
        "phone": mask_phone(phone_plain) if is_support_only else phone_plain,
        "email": prof.email,
        "address": f"{prof.address_detail}, {prof.commune_name}, {prof.province_name}",
        "high_school_12": prof.high_school_12_name,
        "priority_area": prof.priority_area,
        "priority_group": prof.priority_group,
        "conducts": {"10": prof.conduct_10, "11": prof.conduct_11, "12": prof.conduct_12},
        "reviewer_note": prof.reviewer_note,
        "can_view_images": can_view_images,
        "documents": [
            {
                "id": d.id,
                "grade_level": d.grade_level,
                "image_url": storage_service.presign_download(d.object_key, expires_sec=300) if (can_view_images and d.object_key) else None,
                "ocr_student_name": d.ocr_student_name,
                "ocr_class_name": d.ocr_class_name,
                "ocr_grade_level": d.ocr_grade_level,
                "boxes": d.boxes_json if can_view_images else [],
                "name_bbox": d.name_bbox if can_view_images else None,
                "class_bbox": d.class_bbox if can_view_images else None,
                "model_version": d.model_version,
            }
            for d in docs
        ],
        "scores": [
            {
                "id": s.id,
                "grade_level": s.grade_level,
                "subject_code": s.subject_code,
                "subject_name": SUBJECT_DISPLAY_NAMES.get(s.subject_code, s.subject_code),
                "ocr_hk1": s.ocr_hk1,
                "ocr_hk2": s.ocr_hk2,
                "ocr_cn": s.ocr_cn,
                "confirmed_hk1": s.confirmed_hk1,
                "confirmed_hk2": s.confirmed_hk2,
                "confirmed_cn": s.confirmed_cn,
                "conf": s.conf,
                "is_edited": s.is_edited,
                "cell_bbox": s.cell_bbox if can_view_images else None,
                "hk1_bbox": s.hk1_bbox if can_view_images else None,
                "hk2_bbox": s.hk2_bbox if can_view_images else None,
            }
            for s in scores
        ],
        "wishes": [
            {
                "priority_order": w.priority_order,
                "major_code": w.major_code,
                "major_name": (majors_info.get(w.major_code) or {}).get("name", w.major_code),
                "combo_code": w.combo_code,
                "three_subject_score": w.three_subject_score,
                "priority_score": w.priority_score,
                "total_score": w.total_score,
                "is_eligible": w.is_eligible,
                "probability_label": w.probability_label,
            }
            for w in wishes
        ],
        "alerts": [
            {
                "id": a.id,
                "code": a.code,
                "severity": a.severity,
                "grade_level": a.grade_level,
                "subject_code": a.subject_code,
                "staff_message": a.staff_message,
                "is_resolved": a.is_resolved,
            }
            for a in alerts
        ],
        "history": [
            {
                "id": act.id,
                "actor_name": uname,
                "action": act.action,
                "reason": act.reason,
                "created_at": act.created_at.isoformat(),
            }
            for act, uname in actions
        ],
    }


@router.post("/profiles/{profile_id}/action")
async def act_on_profile(
    profile_id: int,
    payload: ReviewActionRequest,
    request: Request,
    ctx: CurrentUserContext = Depends(require("review_approve_update")),
    db: AsyncSession = Depends(get_db),
):
    action = payload.action.upper()
    if action not in ("APPROVE", "NEED_UPDATE", "PROPOSE_REJECT", "REJECT"):
        raise HTTPException(status_code=400, detail="Hành động không hợp lệ")
    if action == "REJECT" and not ctx.has_permission("review_reject"):
        raise HTTPException(status_code=403, detail="Chỉ Trưởng ban tuyển sinh hoặc Admin mới được Từ chối chính thức")

    prof = (await db.execute(select(AdmissionProfile).where(AdmissionProfile.id == profile_id))).scalar_one_or_none()
    if not prof:
        raise HTTPException(status_code=404, detail="Không tìm thấy hồ sơ")

    wishes = (await db.execute(select(ApplicationWish).where(ApplicationWish.profile_id == prof.id))).scalars().all()
    allowed_majors = await _get_scoped_major_codes(db, ctx)
    if not _profile_in_scope(wishes, allowed_majors):
        raise HTTPException(status_code=403, detail="Hồ sơ ngoài phạm vi được phân công")

    status_map = {
        "APPROVE": "APPROVED",
        "NEED_UPDATE": "NEED_UPDATE",
        "PROPOSE_REJECT": "PROPOSE_REJECT",
        "REJECT": "REJECTED",
    }
    prof.status = status_map[action]
    prof.reviewer_note = payload.reason.strip()
    prof.reviewed_at = datetime.now(timezone.utc)

    db.add(ReviewAction(profile_id=prof.id, actor_id=ctx.user.id, action=action, reason=payload.reason.strip()))
    await db.execute(delete(ReviewAssignment).where(ReviewAssignment.profile_id == prof.id))

    if action == "NEED_UPDATE" and prof.email:
        await send_notification(
            db,
            user_id=prof.user_id,
            profile_id=prof.id,
            channel="EMAIL",
            recipient=prof.email,
            template_code="NEED_UPDATE",
            variables={
                "ho_ten": prof.full_name,
                "ma_ho_so": prof.profile_code or str(prof.id),
                "ly_do": payload.reason.strip() or "Vui lòng kiểm tra lại thông tin học bạ",
            },
        )

    await write_audit_log(
        db,
        actor_id=ctx.user.id,
        actor_email=ctx.user.email or "",
        action=f"REVIEW_{action}",
        resource_type="admission_profile",
        resource_id=prof.profile_code or str(prof.id),
        detail={"reason": payload.reason},
        request=request,
    )
    await db.commit()
    await cache_service.delete_prefix("staff:")
    return {"status": prof.status, "message": "Đã cập nhật kết quả duyệt hồ sơ"}


@router.get("/assignments")
async def get_assignments(
    ctx: CurrentUserContext = Depends(require("manage_assignments")),
    db: AsyncSession = Depends(get_db),
):
    rev_users = (
        await db.execute(
            select(User)
            .join(UserRole, User.id == UserRole.user_id)
            .join(Role, UserRole.role_id == Role.id)
            .where(Role.code.in_(["REVIEWER", "ADMISSION_MANAGER"]))
        )
    ).scalars().all()

    scopes_res = (await db.execute(select(UserScope))).scalars().all()
    scopes_by_u: dict[int, list[dict]] = {}
    for s in scopes_res:
        scopes_by_u.setdefault(s.user_id, []).append({"type": s.scope_type, "value": s.scope_value})

    profs = (await db.execute(select(AdmissionProfile))).scalars().all()
    now = datetime.now(timezone.utc)
    overdue = []
    load_by_rev: dict[int, int] = {}
    for p in profs:
        if p.assigned_reviewer_id:
            load_by_rev[p.assigned_reviewer_id] = load_by_rev.get(p.assigned_reviewer_id, 0) + 1
        if p.status in ("SUBMITTED", "REVIEWING") and p.sla_due_at:
            due = p.sla_due_at if p.sla_due_at.tzinfo else p.sla_due_at.replace(tzinfo=timezone.utc)
            if due < now:
                overdue.append({"id": p.id, "profile_code": p.profile_code, "full_name": p.full_name, "sla_due_at": due.isoformat()})

    return {
        "reviewers": [
            {
                "id": u.id,
                "full_name": u.full_name,
                "email": u.email,
                "assigned_count": load_by_rev.get(u.id, 0),
                "scopes": scopes_by_u.get(u.id, []),
            }
            for u in rev_users
        ],
        "overdue_profiles": overdue,
    }


@router.post("/assignments/auto")
async def auto_assign_round_robin(
    payload: AutoAssignRequest,
    ctx: CurrentUserContext = Depends(require("manage_assignments")),
    db: AsyncSession = Depends(get_db),
):
    reviewers = (
        await db.execute(
            select(User)
            .join(UserRole, User.id == UserRole.user_id)
            .join(Role, UserRole.role_id == Role.id)
            .where(Role.code == "REVIEWER", User.is_active == True, User.is_locked == False)  # noqa: E712
        )
    ).scalars().all()
    if not reviewers:
        raise HTTPException(status_code=400, detail="Không có cán bộ xét duyệt nào khả dụng")

    unassigned = (
        await db.execute(
            select(AdmissionProfile).where(
                AdmissionProfile.status.in_(["SUBMITTED", "REVIEWING"]),
                AdmissionProfile.assigned_reviewer_id.is_(None),
            )
        )
    ).scalars().all()

    due_at = datetime.now(timezone.utc) + timedelta(hours=payload.sla_hours)
    for idx, prof in enumerate(unassigned):
        rev = reviewers[idx % len(reviewers)]
        prof.assigned_reviewer_id = rev.id
        prof.sla_due_at = due_at
    await db.commit()
    return {"assigned_count": len(unassigned), "sla_hours": payload.sla_hours}


@router.post("/assignments/reassign")
async def reassign_profile(
    payload: ReassignRequest,
    ctx: CurrentUserContext = Depends(require("manage_assignments")),
    db: AsyncSession = Depends(get_db),
):
    prof = (await db.execute(select(AdmissionProfile).where(AdmissionProfile.id == payload.profile_id))).scalar_one_or_none()
    if not prof:
        raise HTTPException(status_code=404, detail="Không tìm thấy hồ sơ")
    prof.assigned_reviewer_id = payload.reviewer_id
    await db.execute(delete(ReviewAssignment).where(ReviewAssignment.profile_id == prof.id))
    await db.commit()
    await cache_service.delete_prefix("staff:")
    return {"message": "Đã cập nhật phân công"}


@router.get("/admission/quotas")
async def get_admission_quotas(
    ctx: CurrentUserContext = Depends(require("manage_quotas_benchmarks")),
    db: AsyncSession = Depends(get_db),
):
    majors = (await db.execute(select(Major).order_by(Major.stt, Major.code))).scalars().all()
    return {
        "items": [
            {
                "code": m.code,
                "name": m.name,
                "quota": m.quota,
                "benchmark_ref": m.benchmark_ref,
                "projected_benchmark": m.projected_benchmark,
            }
            for m in majors
        ]
    }


@router.put("/admission/quotas")
async def update_admission_quotas(
    payload: UpdateQuotasRequest,
    ctx: CurrentUserContext = Depends(require("manage_quotas_benchmarks")),
    db: AsyncSession = Depends(get_db),
):
    for item in payload.items:
        m = (await db.execute(select(Major).where(Major.code == item.major_code))).scalar_one_or_none()
        if m:
            m.quota = max(0, item.quota)
    await db.commit()
    return {"message": "Đã cập nhật chỉ tiêu"}


def _run_virtual_filtering(
    majors: list[Major],
    profiles: list[AdmissionProfile],
    wishes_by_prof: dict[int, list[ApplicationWish]],
) -> tuple[dict[str, dict], dict[int, tuple[str, str, float]]]:
    """
    Virtual filtering (Lọc ảo):
    - Only APPROVED/ADMITTED/CONFIRMED eligible wishes participate.
    - Ranked by total_score DESC, math_avg DESC, priority_order ASC.
    - Iterative admission: each candidate is admitted to at most 1 highest-priority wish.
    """
    quotas = {m.code: m.quota for m in majors}
    admitted_for_major: dict[str, list[tuple[int, ApplicationWish]]] = {m.code: [] for m in majors}
    cand_admitted: dict[int, tuple[str, str, float]] = {}

    eligible_profiles = [p for p in profiles if p.status in ("APPROVED", "ADMITTED", "CONFIRMED")]

    # Iterative Gale-Shapley / Deferred Acceptance style virtual filtering
    next_wish_idx: dict[int, int] = {p.id: 0 for p in eligible_profiles}
    prof_wishes_sorted: dict[int, list[ApplicationWish]] = {}
    for p in eligible_profiles:
        ws = [w for w in wishes_by_prof.get(p.id, []) if w.is_eligible and w.major_code in quotas]
        ws.sort(key=lambda x: x.priority_order)
        prof_wishes_sorted[p.id] = ws

    changed = True
    while changed:
        changed = False
        for p in eligible_profiles:
            if p.id in cand_admitted:
                continue
            ws = prof_wishes_sorted[p.id]
            idx = next_wish_idx[p.id]
            if idx >= len(ws):
                continue
            w = ws[idx]
            next_wish_idx[p.id] += 1
            changed = True
            admitted_for_major[w.major_code].append((p.id, w))

        # Trim each major to quota (tie-break: total_score DESC, math_avg DESC, priority_order ASC)
        cand_admitted.clear()
        for mcode, entries in admitted_for_major.items():
            entries.sort(key=lambda item: (-item[1].total_score, -item[1].math_avg, item[1].priority_order, item[0]))
            q = quotas.get(mcode, 0)
            kept = entries[:q]
            rejected = entries[q:]
            if rejected:
                changed = True
            admitted_for_major[mcode] = kept
            for pid, w in kept:
                cand_admitted[pid] = (w.major_code, w.combo_code, w.total_score)

    summary: dict[str, dict] = {}
    for m in majors:
        admitted_list = admitted_for_major.get(m.code, [])
        cutoff = min((w.total_score for _, w in admitted_list), default=m.benchmark_ref)
        summary[m.code] = {
            "major_code": m.code,
            "major_name": m.name,
            "quota": m.quota,
            "admitted_count": len(admitted_list),
            "projected_benchmark": round(cutoff, 2),
            "benchmark_ref": m.benchmark_ref,
        }
    return summary, cand_admitted


@router.post("/admission/simulate")
async def simulate_virtual_filtering(
    ctx: CurrentUserContext = Depends(require("manage_quotas_benchmarks")),
    db: AsyncSession = Depends(get_db),
):
    majors = (await db.execute(select(Major).order_by(Major.stt, Major.code))).scalars().all()
    profiles = (await db.execute(select(AdmissionProfile))).scalars().all()
    wishes = (await db.execute(select(ApplicationWish))).scalars().all()
    wishes_by_prof: dict[int, list[ApplicationWish]] = {}
    for w in wishes:
        wishes_by_prof.setdefault(w.profile_id, []).append(w)

    summary, cand_admitted = _run_virtual_filtering(majors, profiles, wishes_by_prof)
    for m in majors:
        m.projected_benchmark = summary[m.code]["projected_benchmark"]
    await db.commit()
    return {
        "total_admitted": len(cand_admitted),
        "majors": list(summary.values()),
    }


@router.post("/admission/publish")
async def publish_admission_results(
    payload: PublishAdmissionRequest,
    request: Request,
    ctx: CurrentUserContext = Depends(require("publish_admission")),
    db: AsyncSession = Depends(get_db),
):
    if payload.confirm_code != "PUBLISH":
        raise HTTPException(status_code=400, detail="Vui lòng xác nhận mã PUBLISH để công bố kết quả")

    rnd = (await db.execute(select(AdmissionRound).order_by(AdmissionRound.id.desc()))).scalars().first()
    majors = (await db.execute(select(Major).order_by(Major.stt, Major.code))).scalars().all()
    profiles = (await db.execute(select(AdmissionProfile))).scalars().all()
    wishes = (await db.execute(select(ApplicationWish))).scalars().all()
    wishes_by_prof: dict[int, list[ApplicationWish]] = {}
    for w in wishes:
        wishes_by_prof.setdefault(w.profile_id, []).append(w)

    summary, cand_admitted = _run_virtual_filtering(majors, profiles, wishes_by_prof)
    major_names = {m.code: m.name for m in majors}

    for p in profiles:
        if p.id in cand_admitted:
            mcode, ccode, score = cand_admitted[p.id]
            p.status = "ADMITTED"
            p.admitted_major_code = mcode
            p.admitted_combo_code = ccode
            p.admitted_score = score
            for w in wishes_by_prof.get(p.id, []):
                w.admission_status = "ADMITTED" if w.major_code == mcode else "NOT_ADMITTED"
            if p.email:
                await send_notification(
                    db,
                    user_id=p.user_id,
                    profile_id=p.id,
                    channel="EMAIL",
                    recipient=p.email,
                    template_code="ADMITTED_RESULT",
                    variables={
                        "ho_ten": p.full_name,
                        "ma_ho_so": p.profile_code or str(p.id),
                        "ly_do": f"Trúng tuyển sớm ngành {major_names.get(mcode, mcode)} ({mcode}) với {score:.2f} điểm",
                    },
                )

    if rnd:
        rnd.is_published = True
        rnd.is_locked = True
        rnd.status = "PUBLISHED"

    await write_audit_log(
        db,
        actor_id=ctx.user.id,
        actor_email=ctx.user.email or "",
        action="PUBLISH_ADMISSION",
        resource_type="admission_round",
        resource_id=rnd.code if rnd else "2026",
        detail={"total_admitted": len(cand_admitted)},
        request=request,
    )
    await db.commit()
    await cache_service.delete_prefix("staff:")
    return {"message": "Đã khóa và công bố kết quả sơ tuyển", "total_admitted": len(cand_admitted)}
