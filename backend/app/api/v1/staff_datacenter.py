import csv
import io
import json
import re
import zipfile
from datetime import datetime, timezone
from typing import Optional

import openpyxl
from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from pydantic import BaseModel
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import write_audit_log
from app.core.cache import cache_service
from app.core.rbac import CurrentUserContext, require
from app.core.security import decrypt_pii
from app.core.storage import storage_service
from app.core.vn_text import remove_accents
from app.db.session import get_db
from app.models.admission import (
    AdmissionProfile,
    ApplicationWish,
    PriorityProof,
    TranscriptDocument,
    TranscriptScore,
)
from app.models.catalog import AdmissionRound, Faculty, Major
from app.models.operations import DataExport, DataImport

router = APIRouter(prefix="/staff/datacenter", tags=["Staff DataCenter"])


class MajorUpsertRequest(BaseModel):
    code: str
    name: str
    quota: int = 80
    faculty_id: Optional[int] = None
    accepted_combinations: list[str]
    benchmark_ref: float = 18.0
    year: int = 2026
    note: str = ""


class RoundCreateRequest(BaseModel):
    code: str
    name: str
    year: int = 2026
    start_at: datetime
    end_at: datetime
    max_wishes: int = 10


class RoundUpdateRequest(BaseModel):
    status: Optional[str] = None
    is_locked: Optional[bool] = None
    max_wishes: Optional[int] = None


# --- Tab 1: Danh muc ---
@router.get("/catalog")
async def get_catalog(ctx: CurrentUserContext = Depends(require("manage_data_center")), db: AsyncSession = Depends(get_db)):
    majors = (await db.execute(select(Major).order_by(Major.year.desc(), Major.stt, Major.code))).scalars().all()
    faculties = (await db.execute(select(Faculty).order_by(Faculty.code))).scalars().all()
    return {
        "majors": [
            {
                "id": m.id,
                "stt": m.stt,
                "code": m.code,
                "name": m.name,
                "quota": m.quota,
                "faculty_id": m.faculty_id,
                "accepted_combinations": m.accepted_combinations,
                "benchmark_ref": m.benchmark_ref,
                "year": m.year,
                "note": m.note,
            }
            for m in majors
        ],
        "faculties": [{"id": f.id, "code": f.code, "name": f.name} for f in faculties],
    }


@router.post("/catalog/majors")
async def upsert_major(payload: MajorUpsertRequest, ctx: CurrentUserContext = Depends(require("manage_data_center")), db: AsyncSession = Depends(get_db)):
    m = (await db.execute(select(Major).where(Major.code == payload.code, Major.year == payload.year))).scalar_one_or_none()
    if not m:
        m = Major(code=payload.code, year=payload.year, name=payload.name, name_unaccent=remove_accents(payload.name))
        db.add(m)
    m.name = payload.name
    m.name_unaccent = remove_accents(payload.name)
    m.quota = payload.quota
    m.faculty_id = payload.faculty_id
    m.accepted_combinations = payload.accepted_combinations
    m.benchmark_ref = payload.benchmark_ref
    m.note = payload.note
    await cache_service.delete_prefix("public:majors")
    await cache_service.delete_prefix("catalog:")
    await db.commit()
    return {"message": "Đã lưu ngành học", "code": m.code}


@router.get("/catalog/export-excel")
async def export_catalog_excel(ctx: CurrentUserContext = Depends(require("import_export_data")), db: AsyncSession = Depends(get_db)):
    majors = (await db.execute(select(Major).order_by(Major.year.desc(), Major.stt))).scalars().all()
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Majors"
    ws.append(["STT", "Ma_nganh", "Ten_nganh", "Chi_tieu", "To_hop", "Diem_chuan", "Nam", "Ghi_chu"])
    for m in majors:
        ws.append([m.stt, m.code, m.name, m.quota, ",".join(m.accepted_combinations or []), m.benchmark_ref, m.year, m.note])

    buf = io.BytesIO()
    wb.save(buf)
    key = f"exports/catalog_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.xlsx"
    storage_service.put_bytes(key, buf.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    db.add(DataExport(actor_id=ctx.user.id, job_type="CATALOG_EXCEL", file_key=key))
    await db.commit()
    return {"download_url": storage_service.presign_download(key, 300), "file_key": key}


@router.post("/catalog/import-excel")
async def import_catalog_excel(
    file: UploadFile = File(...),
    ctx: CurrentUserContext = Depends(require("import_export_data")),
    db: AsyncSession = Depends(get_db),
):
    raw = await file.read()
    wb = openpyxl.load_workbook(io.BytesIO(raw), data_only=True)
    ws = wb.active
    errors = []
    valid_rows = []
    for r_idx, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
        if not row or not row[1]:
            continue
        stt, code, name, quota, combos_str, benchmark, year, note = (list(row) + [None] * 8)[:8]
        try:
            q_int = int(quota or 60)
            b_float = float(benchmark or 18.0)
            y_int = int(year or 2026)
            combos = [c.strip().upper() for c in str(combos_str or "").split(",") if c.strip()]
            if not combos:
                raise ValueError("Thiếu tổ hợp môn")
            valid_rows.append((int(stt or r_idx - 1), str(code).strip(), str(name).strip(), q_int, combos, b_float, y_int, str(note or "")))
        except Exception as exc:
            errors.append({"row": r_idx, "error": str(exc)})

    if errors:
        return {"status": "VALIDATION_ERROR", "errors": errors, "imported": 0}

    for stt, code, name, q_int, combos, b_float, y_int, note in valid_rows:
        m = (await db.execute(select(Major).where(Major.code == code, Major.year == y_int))).scalar_one_or_none()
        if not m:
            m = Major(code=code, year=y_int, name=name, name_unaccent=remove_accents(name))
            db.add(m)
        m.stt = stt
        m.name = name
        m.name_unaccent = remove_accents(name)
        m.quota = q_int
        m.accepted_combinations = combos
        m.benchmark_ref = b_float
        m.note = note

    db.add(DataImport(actor_id=ctx.user.id, job_type="CATALOG_EXCEL", file_key=file.filename or "import.xlsx", summary={"imported": len(valid_rows)}))
    await cache_service.delete_prefix("public:majors")
    await cache_service.delete_prefix("catalog:")
    await db.commit()
    return {"status": "DONE", "imported": len(valid_rows), "errors": []}


# --- Tab 2: Dot tuyen sinh ---
@router.get("/rounds")
async def list_rounds(ctx: CurrentUserContext = Depends(require("manage_data_center")), db: AsyncSession = Depends(get_db)):
    rounds = (await db.execute(select(AdmissionRound).order_by(AdmissionRound.id.desc()))).scalars().all()
    return {
        "items": [
            {
                "id": r.id,
                "code": r.code,
                "name": r.name,
                "year": r.year,
                "start_at": r.start_at.isoformat(),
                "end_at": r.end_at.isoformat(),
                "status": r.status,
                "is_locked": r.is_locked,
                "is_published": r.is_published,
                "max_wishes": r.max_wishes,
            }
            for r in rounds
        ]
    }


@router.post("/rounds")
async def create_round(payload: RoundCreateRequest, ctx: CurrentUserContext = Depends(require("manage_data_center")), db: AsyncSession = Depends(get_db)):
    r = AdmissionRound(
        code=payload.code,
        name=payload.name,
        year=payload.year,
        start_at=payload.start_at,
        end_at=payload.end_at,
        max_wishes=payload.max_wishes,
        status="OPEN",
    )
    db.add(r)
    await cache_service.delete_prefix("public:rounds")
    await db.commit()
    return {"id": r.id, "code": r.code}


@router.patch("/rounds/{round_id}")
async def update_round(round_id: int, payload: RoundUpdateRequest, ctx: CurrentUserContext = Depends(require("manage_data_center")), db: AsyncSession = Depends(get_db)):
    r = (await db.execute(select(AdmissionRound).where(AdmissionRound.id == round_id))).scalar_one_or_none()
    if not r:
        raise HTTPException(status_code=404, detail="Không tìm thấy đợt tuyển sinh")
    if payload.status is not None:
        r.status = payload.status
    if payload.is_locked is not None:
        r.is_locked = payload.is_locked
    if payload.max_wishes is not None:
        r.max_wishes = payload.max_wishes
    await cache_service.delete_prefix("public:rounds")
    await db.commit()
    return {"message": "Đã cập nhật đợt tuyển sinh"}


# --- Tab 3: Du lieu thi sinh ---
@router.post("/exports/candidates")
async def export_candidates(
    format: str = "excel",  # excel | csv
    status_filter: str = "",
    ctx: CurrentUserContext = Depends(require("import_export_data")),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(AdmissionProfile).order_by(AdmissionProfile.id)
    if status_filter:
        stmt = stmt.where(AdmissionProfile.status == status_filter)
    profs = (await db.execute(stmt)).scalars().all()
    wishes = (await db.execute(select(ApplicationWish).order_by(ApplicationWish.priority_order))).scalars().all()
    wishes_by_prof: dict[int, list[ApplicationWish]] = {}
    for w in wishes:
        wishes_by_prof.setdefault(w.profile_id, []).append(w)

    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    headers = ["Ma_ho_so", "Ho_ten", "Ngay_sinh", "CCCD", "SDT", "Email", "Khu_vuc", "Doi_tuong", "Trang_thai", "NV1_Nganh", "NV1_To_hop", "NV1_Diem"]
    rows_data = []
    for p in profs:
        ws = wishes_by_prof.get(p.id, [])
        w1 = ws[0] if ws else None
        rows_data.append([
            p.profile_code or "",
            p.full_name,
            p.dob,
            decrypt_pii(p.cccd_encrypted) or "",
            decrypt_pii(p.phone_encrypted) or "",
            p.email,
            p.priority_area,
            p.priority_group,
            p.status,
            w1.major_code if w1 else "",
            w1.combo_code if w1 else "",
            w1.total_score if w1 else "",
        ])

    if format == "csv":
        sbuf = io.StringIO()
        writer = csv.writer(sbuf)
        writer.writerow(headers)
        writer.writerows(rows_data)
        key = f"exports/candidates_{ts}.csv"
        storage_service.put_bytes(key, sbuf.getvalue().encode("utf-8-sig"), "text/csv")
    else:
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "ThiSinh_MDA"
        ws.append(headers)
        for r in rows_data:
            ws.append(r)
        buf = io.BytesIO()
        wb.save(buf)
        key = f"exports/candidates_{ts}.xlsx"
        storage_service.put_bytes(key, buf.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

    db.add(DataExport(actor_id=ctx.user.id, job_type=f"CANDIDATES_{format.upper()}", file_key=key))
    await db.commit()
    return {"download_url": storage_service.presign_download(key, 300), "count": len(rows_data)}


@router.post("/exports/images-zip")
async def export_images_zip(major_code: str = "", ctx: CurrentUserContext = Depends(require("import_export_data")), db: AsyncSession = Depends(get_db)):
    docs = (await db.execute(select(TranscriptDocument))).scalars().all()
    profs = {p.id: p for p in (await db.execute(select(AdmissionProfile))).scalars().all()}
    wishes_all = (await db.execute(select(ApplicationWish))).scalars().all()
    prof_majors: dict[int, set[str]] = {}
    for w in wishes_all:
        prof_majors.setdefault(w.profile_id, set()).add(w.major_code)

    buf = io.BytesIO()
    count = 0
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for d in docs:
            if not d.object_key or d.manual_entry:
                continue
            if major_code and major_code not in prof_majors.get(d.profile_id, set()):
                continue
            try:
                data = storage_service.get_bytes(d.object_key)
                pcode = profs[d.profile_id].profile_code if d.profile_id in profs else f"p{d.profile_id}"
                zf.writestr(f"{pcode}_lop{d.grade_level}.jpg", data)
                count += 1
            except FileNotFoundError:
                continue

    key = f"exports/images_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.zip"
    storage_service.put_bytes(key, buf.getvalue(), "application/zip")
    db.add(DataExport(actor_id=ctx.user.id, job_type="IMAGES_ZIP", file_key=key))
    await db.commit()
    return {"download_url": storage_service.presign_download(key, 300), "image_count": count}


# --- Tab 4: Chat luong du lieu ---
@router.get("/quality")
async def get_data_quality(ctx: CurrentUserContext = Depends(require("manage_data_center")), db: AsyncSession = Depends(get_db)):
    profs = (await db.execute(select(AdmissionProfile))).scalars().all()
    scores = (await db.execute(select(TranscriptScore))).scalars().all()
    docs = (await db.execute(select(TranscriptDocument))).scalars().all()

    issues = []
    # 1. Invalid phone/email
    for p in profs:
        phone = decrypt_pii(p.phone_encrypted) or ""
        if phone and not re.match(r"^0\d{9,10}$", phone):
            issues.append({"type": "INVALID_PHONE", "profile_id": p.id, "profile_code": p.profile_code, "detail": f"SĐT sai định dạng: {phone}"})
        if p.email and "@" not in p.email:
            issues.append({"type": "INVALID_EMAIL", "profile_id": p.id, "profile_code": p.profile_code, "detail": f"Email sai định dạng: {p.email}"})

    # 2. Out-of-range scores
    for s in scores:
        for val in (s.confirmed_cn, s.confirmed_hk1, s.confirmed_hk2):
            if val is not None and (val < 0 or val > 10):
                issues.append({"type": "SCORE_OUT_OF_RANGE", "profile_id": s.profile_id, "detail": f"Điểm {s.subject_code} lớp {s.grade_level}: {val}"})

    # 3. Duplicate image hashes across profiles
    hash_map: dict[str, list[TranscriptDocument]] = {}
    for d in docs:
        if d.phash:
            hash_map.setdefault(d.phash, []).append(d)
    for ph, dlist in hash_map.items():
        if len({d.profile_id for d in dlist}) > 1:
            issues.append({"type": "DUPLICATE_PHASH", "detail": f"Trùng pHash {ph} ở các hồ sơ {[d.profile_id for d in dlist]}"})

    return {"issues": issues, "total_issues": len(issues)}


# --- Tab 5: Kho anh ---
@router.get("/storage-stats")
async def get_storage_stats(ctx: CurrentUserContext = Depends(require("manage_data_center")), db: AsyncSession = Depends(get_db)):
    objs = storage_service.list_objects()
    docs_keys = {d.object_key for d in (await db.execute(select(TranscriptDocument))).scalars().all() if d.object_key}
    proof_keys = {p.object_key for p in (await db.execute(select(PriorityProof))).scalars().all() if p.object_key}
    referenced = docs_keys | proof_keys
    orphans = [o for o in objs if o["key"].startswith("uploads/") and o["key"] not in referenced]
    total_bytes = sum(o["size"] for o in objs)
    return {
        "total_objects": len(objs),
        "total_bytes": total_bytes,
        "orphan_count": len(orphans),
        "orphans": orphans[:50],
    }


@router.post("/storage-cleanup")
async def cleanup_orphan_images(ctx: CurrentUserContext = Depends(require("manage_data_center")), db: AsyncSession = Depends(get_db)):
    objs = storage_service.list_objects()
    docs_keys = {d.object_key for d in (await db.execute(select(TranscriptDocument))).scalars().all() if d.object_key}
    proof_keys = {p.object_key for p in (await db.execute(select(PriorityProof))).scalars().all() if p.object_key}
    referenced = docs_keys | proof_keys
    deleted = 0
    for o in objs:
        if o["key"].startswith("uploads/") and o["key"] not in referenced:
            storage_service.delete(o["key"])
            deleted += 1
    return {"deleted_orphans": deleted}


# --- Tab 6: Du lieu doc hoc ba (OCR corrections for retraining) ---
@router.get("/ocr-corrections")
async def list_ocr_corrections(ctx: CurrentUserContext = Depends(require("manage_data_center")), db: AsyncSession = Depends(get_db)):
    rows = (
        await db.execute(
            select(TranscriptScore, TranscriptDocument.object_key)
            .outerjoin(TranscriptDocument, TranscriptScore.document_id == TranscriptDocument.id)
            .where(TranscriptScore.is_edited == True)  # noqa: E712
            .order_by(TranscriptScore.id.desc())
            .limit(200)
        )
    ).all()
    return {
        "items": [
            {
                "score_id": s.id,
                "profile_id": s.profile_id,
                "grade_level": s.grade_level,
                "subject_code": s.subject_code,
                "ocr_cn": s.ocr_cn,
                "confirmed_cn": s.confirmed_cn,
                "cell_bbox": s.cell_bbox,
                "object_key": okey,
            }
            for s, okey in rows
        ]
    }


@router.post("/ocr-corrections/export")
async def export_ocr_corrections(ctx: CurrentUserContext = Depends(require("manage_data_center")), db: AsyncSession = Depends(get_db)):
    rows = (
        await db.execute(
            select(TranscriptScore, TranscriptDocument.object_key)
            .outerjoin(TranscriptDocument, TranscriptScore.document_id == TranscriptDocument.id)
            .where(TranscriptScore.is_edited == True)  # noqa: E712
        )
    ).all()
    sbuf = io.StringIO()
    writer = csv.writer(sbuf)
    writer.writerow(["score_id", "object_key", "grade_level", "subject_code", "ocr_cn", "confirmed_cn", "cell_bbox"])
    for s, okey in rows:
        writer.writerow([s.id, okey or "", s.grade_level, s.subject_code, s.ocr_cn, s.confirmed_cn, json.dumps(s.cell_bbox)])

    key = f"exports/ocr_corrections_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.csv"
    storage_service.put_bytes(key, sbuf.getvalue().encode("utf-8-sig"), "text/csv")
    return {"download_url": storage_service.presign_download(key, 300), "count": len(rows)}


# --- Tab 7: Sao luu & luu tru ---
@router.get("/backups")
async def list_backups(ctx: CurrentUserContext = Depends(require("manage_data_center"))):
    objs = storage_service.list_objects()
    backups = [o for o in objs if o["key"].startswith("backups/")]
    return {"items": sorted(backups, key=lambda x: x["key"], reverse=True)}


@router.post("/backups/create")
async def create_backup(request: Request, ctx: CurrentUserContext = Depends(require("backup_restore")), db: AsyncSession = Depends(get_db)):
    profs = (await db.execute(select(AdmissionProfile))).scalars().all()
    majors = (await db.execute(select(Major))).scalars().all()
    snapshot = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "profiles_count": len(profs),
        "majors_count": len(majors),
        "profile_codes": [p.profile_code for p in profs if p.profile_code],
    }
    key = f"backups/snapshot_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"
    storage_service.put_bytes(key, json.dumps(snapshot, ensure_ascii=False, indent=2).encode("utf-8"), "application/json")
    await write_audit_log(db, actor_id=ctx.user.id, actor_email=ctx.user.email or "", action="CREATE_BACKUP", resource_type="system", resource_id=key, request=request)
    await db.commit()
    return {"file_key": key, "download_url": storage_service.presign_download(key, 300)}
