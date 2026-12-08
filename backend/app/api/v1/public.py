from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.cache import cache_service
from app.core.vn_text import remove_accents
from app.db.session import get_db
from app.models.catalog import (
    AdmissionRound,
    Commune,
    HighSchool,
    Major,
    PriorityArea,
    PriorityGroup,
    Province,
    Subject,
    SubjectCombination,
)
from app.scoring import (
    calc_all_combinations,
    calc_subject_averages,
    get_probability_label,
    pick_best_combo_for_major,
)

router = APIRouter(prefix="/public", tags=["Public"])


class ScorePreviewRequest(BaseModel):
    scores: Dict[int, Dict[str, Optional[float]]]  # {10: {TOAN: 8.0, ...}, 11: ..., 12: ...}
    priority_area: str = "KV3"
    priority_group: str = "NONE"
    conduct_10: str = "Tốt"
    conduct_11: str = "Tốt"
    conduct_12: str = "Tốt"


@router.get("/majors")
async def list_public_majors(q: str = Query(default=""), db: AsyncSession = Depends(get_db)):
    cache_key = "public:majors:all"
    majors_list = await cache_service.get_json(cache_key)
    if majors_list is None:
        combos_res = await db.execute(select(SubjectCombination))
        combo_desc = {c.code: c.description for c in combos_res.scalars().all()}

        res = await db.execute(
            select(Major).options(selectinload(Major.faculty)).where(Major.is_active == True).order_by(Major.stt, Major.code)  # noqa: E712
        )
        rows = res.scalars().all()
        majors_list = [
            {
                "id": m.id,
                "stt": m.stt,
                "code": m.code,
                "name": m.name,
                "name_unaccent": m.name_unaccent,
                "quota": m.quota,
                "faculty_code": m.faculty.code if m.faculty else "",
                "faculty_name": m.faculty.name if m.faculty else "",
                "combos": m.accepted_combinations,
                "combo_details": {c: combo_desc.get(c, c) for c in (m.accepted_combinations or [])},
                "benchmark": m.benchmark_ref,
                "note": m.note,
            }
            for m in rows
        ]
        await cache_service.set_json(cache_key, majors_list, ttl_seconds=600)

    q_norm = remove_accents(q)
    if q_norm:
        filtered = [
            m
            for m in majors_list
            if q_norm in m["name_unaccent"] or q_norm in m["code"].lower()
        ]
        return {"items": filtered, "total": len(filtered)}
    return {"items": majors_list, "total": len(majors_list)}


@router.get("/combinations")
async def list_public_combinations(db: AsyncSession = Depends(get_db)):
    cache_key = "public:combinations"
    cached = await cache_service.get_json(cache_key)
    if cached is not None:
        return cached

    subjects = (await db.execute(select(Subject).order_by(Subject.id))).scalars().all()
    combos = (await db.execute(select(SubjectCombination).order_by(SubjectCombination.code))).scalars().all()
    areas = (await db.execute(select(PriorityArea))).scalars().all()
    groups = (await db.execute(select(PriorityGroup))).scalars().all()

    data = {
        "subjects": [{"code": s.code, "name": s.name} for s in subjects],
        "combinations": [
            {"code": c.code, "subject_codes": c.subject_codes, "description": c.description}
            for c in combos
        ],
        "priority_areas": [{"code": a.code, "name": a.name, "points": a.points} for a in areas],
        "priority_groups": [{"code": g.code, "name": g.name, "points": g.points} for g in groups],
    }
    await cache_service.set_json(cache_key, data, ttl_seconds=600)
    return data


@router.get("/rounds/current")
async def get_current_round(db: AsyncSession = Depends(get_db)):
    cache_key = "public:rounds:current"
    cached = await cache_service.get_json(cache_key)
    if cached is not None:
        return cached

    rnd = (await db.execute(select(AdmissionRound).order_by(AdmissionRound.id.desc()))).scalars().first()
    if not rnd:
        return None
    data = {
        "id": rnd.id,
        "code": rnd.code,
        "name": rnd.name,
        "year": rnd.year,
        "start_at": rnd.start_at.isoformat(),
        "end_at": rnd.end_at.isoformat(),
        "status": rnd.status,
        "is_locked": rnd.is_locked,
        "is_published": rnd.is_published,
        "method": rnd.method,
        "max_wishes": rnd.max_wishes,
    }
    await cache_service.set_json(cache_key, data, ttl_seconds=600)
    return data


@router.get("/locations")
async def get_locations(province_code: Optional[str] = None, q: str = "", db: AsyncSession = Depends(get_db)):
    provinces = (await db.execute(select(Province).order_by(Province.code))).scalars().all()
    comm_stmt = select(Commune)
    if province_code:
        comm_stmt = comm_stmt.where(Commune.province_code == province_code)
    communes = (await db.execute(comm_stmt.order_by(Commune.code))).scalars().all()

    hs_stmt = select(HighSchool)
    if province_code:
        hs_stmt = hs_stmt.where(HighSchool.province_code == province_code)
    high_schools = (await db.execute(hs_stmt.order_by(HighSchool.name))).scalars().all()
    q_norm = remove_accents(q)
    if q_norm:
        high_schools = [h for h in high_schools if q_norm in h.name_unaccent or q_norm in h.code.lower()]

    return {
        "provinces": [{"code": p.code, "name": p.name} for p in provinces],
        "communes": [{"province_code": c.province_code, "code": c.code, "name": c.name} for c in communes],
        "high_schools": [
            {
                "code": h.code,
                "name": h.name,
                "province_code": h.province_code,
                "province_name": h.province_name,
                "priority_area": h.priority_area,
            }
            for h in high_schools
        ],
    }


@router.post("/score-preview")
async def score_preview(payload: ScorePreviewRequest, db: AsyncSession = Depends(get_db)):
    avgs = calc_subject_averages(payload.scores)
    combos_res = (await db.execute(select(SubjectCombination))).scalars().all()
    cmap = {c.code: c.subject_codes for c in combos_res} or None

    all_combos = calc_all_combinations(
        avgs,
        payload.priority_area,
        payload.priority_group,
        payload.conduct_10,
        payload.conduct_11,
        payload.conduct_12,
        combinations_map=cmap,
        deduplicate_same_subjects=True,
    )

    majors = (await db.execute(select(Major).where(Major.is_active == True))).scalars().all()  # noqa: E712
    suggested_majors: List[dict] = []
    for m in majors:
        best = pick_best_combo_for_major(
            m.accepted_combinations or [],
            avgs,
            payload.priority_area,
            payload.priority_group,
            payload.conduct_10,
            payload.conduct_11,
            payload.conduct_12,
            combinations_map=cmap,
        )
        if best is None:
            continue
        diff = round(best.total_score - m.benchmark_ref, 2)
        suggested_majors.append(
            {
                "major_code": m.code,
                "major_name": m.name,
                "best_combo": best.combo_code,
                "three_subject_score": best.three_subject_score,
                "priority_score": best.priority_score,
                "total_score": best.total_score,
                "benchmark": m.benchmark_ref,
                "diff": diff,
                "is_eligible": best.is_eligible,
                "probability_label": get_probability_label(best.total_score, m.benchmark_ref, best.is_eligible),
            }
        )

    suggested_majors.sort(key=lambda x: (-int(x["is_eligible"]), -x["diff"]))
    return {
        "subject_averages": avgs,
        "combinations": all_combos,
        "matching_majors": suggested_majors,
    }
