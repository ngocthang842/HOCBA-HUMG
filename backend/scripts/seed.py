import asyncio
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select, text

from app.core.config import ROOT_DIR, settings
from app.core.rbac import ROLE_PERMISSIONS_MATRIX
from app.core.security import encrypt_pii, hash_lookup, hash_password
from app.core.vn_text import remove_accents
import app.db.session as db_session
from app.db.session import AsyncSessionLocal, Base
from app.models import (
    AdmissionProfile,
    AdmissionRound,
    ApplicationWish,
    Commune,
    Faculty,
    HighSchool,
    KnowledgeDoc,
    Major,
    NotificationTemplate,
    Permission,
    PriorityArea,
    PriorityGroup,
    Province,
    Role,
    RolePermission,
    Subject,
    SubjectCombination,
    SystemSetting,
    TranscriptDocument,
    TranscriptScore,
    User,
    UserRole,
    UserScope,
)
import io
from PIL import Image, ImageDraw
from app.core.storage import storage_service
from app.ocr.subject_mapping import SUBJECT_DISPLAY_NAMES
from app.scoring import calc_combination_score, calc_subject_averages, get_probability_label
from app.services.alerts import recompute_profile_alerts


FACULTY_DEFS = [
    ("CNTT", "Khoa Công nghệ thông tin"),
    ("DK", "Khoa Dầu khí và Năng lượng"),
    ("MO", "Khoa Mỏ"),
    ("DC", "Khoa Khoa học và Kỹ thuật Địa chất"),
    ("CD", "Khoa Cơ - Điện"),
    ("XD", "Khoa Xây dựng, Trắc địa - Bản đồ & Môi trường"),
    ("KT", "Khoa Kinh tế, Ngoại ngữ & Công nghệ hóa"),
]

MAJOR_FACULTY_MAP = {
    "7460108": "CNTT", "7480201": "CNTT", "7480201TL": "CNTT", "7480206": "CNTT",
    "7520604": "DK", "7520605": "DK", "7520606": "DK",
    "7520601": "MO", "7520601TL": "MO", "7520607": "MO", "7850202": "MO", "7850196": "MO",
    "7440201": "DC", "7440229": "DC", "7520501": "DC", "7520501TL": "DC", "7520502": "DC", "7520505": "DC", "7810105": "DC",
    "7520103": "CD", "7520116": "CD", "7520201": "CD", "7520216TL": "CD",
    "7520121": "XD", "7520320": "XD", "7520503": "XD", "7580106": "XD", "7580109": "XD",
    "7580201TL": "XD", "7580204": "XD", "7580211": "XD", "7580212": "XD", "7850101": "XD", "7850103": "XD",
    "7220201": "KT", "7220204": "KT", "7340101": "KT", "7340201": "KT", "7340301": "KT",
    "7510401": "KT", "7510402": "KT", "7510601": "KT", "7520301": "KT", "7520309": "KT", "7720203": "KT",
}

PROVINCES_SEED = [
    ("01", "Thành phố Hà Nội", [("01001", "Phường Đông Ngạc"), ("01002", "Phường Cổ Nhuế 2"), ("01003", "Xã Minh Khai")]),
    ("22", "Tỉnh Quảng Ninh", [("22001", "Phường Hồng Gai"), ("22002", "Phường Cẩm Thủy"), ("22003", "Xã Đông Xá")]),
    ("30", "Tỉnh Hải Dương", [("30001", "Phường Trần Hưng Đạo"), ("30002", "Xã Tân Trường")]),
    ("36", "Tỉnh Nam Định", [("36001", "Phường Vị Xuyên"), ("36002", "Xã Hải Hậu")]),
    ("40", "Tỉnh Nghệ An", [("40001", "Phường Trường Thi"), ("40002", "Xã Con Cuông")]),
    ("10", "Tỉnh Lào Cai", [("10001", "Phường Kim Tân"), ("10002", "Xã Bắc Hà")]),
]

HIGH_SCHOOLS_SEED = [
    ("01001", "THPT Chu Văn An - Hà Nội", "01", "Thành phố Hà Nội", "KV3"),
    ("01002", "THPT Nguyễn Thị Minh Khai - Hà Nội", "01", "Thành phố Hà Nội", "KV3"),
    ("01003", "THPT Xuân Đỉnh - Hà Nội", "01", "Thành phố Hà Nội", "KV3"),
    ("01004", "THPT Cổ Loa - Đông Anh - Hà Nội", "01", "Thành phố Hà Nội", "KV2-NT"),
    ("22001", "THPT Hòn Gai - Quảng Ninh", "22", "Tỉnh Quảng Ninh", "KV2"),
    ("22002", "THPT Cẩm Phả - Quảng Ninh", "22", "Tỉnh Quảng Ninh", "KV2"),
    ("22003", "THPT Bình Liêu - Quảng Ninh", "22", "Tỉnh Quảng Ninh", "KV1"),
    ("30001", "THPT Chuyên Nguyễn Trãi - Hải Dương", "30", "Tỉnh Hải Dương", "KV2"),
    ("30002", "THPT Cẩm Giàng - Hải Dương", "30", "Tỉnh Hải Dương", "KV2-NT"),
    ("36001", "THPT Lê Hồng Phong - Nam Định", "36", "Tỉnh Nam Định", "KV2"),
    ("36002", "THPT A Hải Hậu - Nam Định", "36", "Tỉnh Nam Định", "KV2-NT"),
    ("40001", "THPT Huỳnh Thúc Kháng - Nghệ An", "40", "Tỉnh Nghệ An", "KV2"),
    ("40002", "THPT Con Cuông - Nghệ An", "40", "Tỉnh Nghệ An", "KV1"),
    ("10001", "THPT Số 1 TP Lào Cai", "10", "Tỉnh Lào Cai", "KV1"),
    ("10002", "THPT Số 1 Bắc Hà - Lào Cai", "10", "Tỉnh Lào Cai", "KV1"),
]

ROLE_META = {
    "SUPER_ADMIN": ("Quản trị hệ thống", 0),
    "ADMISSION_MANAGER": ("Trưởng ban tuyển sinh", 1),
    "REVIEWER": ("Cán bộ xét duyệt", 2),
    "SUPPORT": ("Cán bộ hỗ trợ", 3),
    "CANDIDATE": ("Thí sinh", 4),
}


def _make_demo_transcript_bytes(student_name: str, class_name: str, subj_scores: dict[str, float]) -> bytes:
    w, h = 1000, 1400
    img = Image.new("RGB", (w, h), (252, 251, 247))
    draw = ImageDraw.Draw(img)
    draw.rectangle([40, 40, w - 40, h - 40], outline=(30, 79, 163), width=3)
    draw.text((80, 65), "HOC BA TRUNG HOC PHO THONG - BANG DIEM CA NAM", fill=(11, 46, 107))
    # Name box [0.18, 0.085, 0.40, 0.042] & Class box [0.68, 0.085, 0.14, 0.042]
    nx, ny, nw, nh = int(0.18 * w), int(0.085 * h), int(0.40 * w), int(0.042 * h)
    cx, cy, cw, ch = int(0.68 * w), int(0.085 * h), int(0.14 * w), int(0.042 * h)
    draw.text((80, ny + 15), "Ho ten:", fill=(60, 60, 60))
    draw.rectangle([nx, ny, nx + nw, ny + nh], outline=(180, 195, 220), fill=(255, 255, 255))
    draw.text((nx + 12, ny + 18), remove_accents(student_name).upper(), fill=(15, 23, 42))
    draw.text((cx - 55, cy + 15), "Lop:", fill=(60, 60, 60))
    draw.rectangle([cx, cy, cx + cw, cy + ch], outline=(180, 195, 220), fill=(255, 255, 255))
    draw.text((cx + 18, cy + 18), class_name, fill=(15, 23, 42))

    # Table headers
    draw.rectangle([int(0.06 * w), int(0.16 * h), int(0.94 * w), int(0.22 * h)], fill=(232, 240, 252), outline=(140, 160, 190))
    draw.text((int(0.10 * w), int(0.185 * h)), "MON HOC", fill=(11, 46, 107))
    draw.text((int(0.53 * w), int(0.185 * h)), "HK1", fill=(11, 46, 107))
    draw.text((int(0.67 * w), int(0.185 * h)), "HK2", fill=(11, 46, 107))
    draw.text((int(0.82 * w), int(0.185 * h)), "CA NAM", fill=(11, 46, 107))

    for s_idx, (scode, sname) in enumerate(SUBJECT_DISPLAY_NAMES.items()):
        ry = 0.23 + s_idx * 0.052
        y0, y1 = int(ry * h), int((ry + 0.046) * h)
        draw.rectangle([int(0.06 * w), y0, int(0.94 * w), y1], outline=(205, 214, 228), fill=(255, 255, 255))
        draw.text((int(0.09 * w), y0 + 22), remove_accents(sname).upper(), fill=(30, 41, 59))
        val = subj_scores.get(scode, 8.0)
        draw.text((int(0.53 * w), y0 + 22), f"{val:.1f}", fill=(51, 65, 85))
        draw.text((int(0.67 * w), y0 + 22), f"{val:.1f}", fill=(51, 65, 85))
        draw.rectangle([int(0.78 * w), y0, int(0.91 * w), y1], outline=(170, 190, 225), fill=(248, 250, 255))
        draw.text((int(0.825 * w), y0 + 22), f"{val:.1f}", fill=(11, 46, 107))

    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=88)
    return buf.getvalue()


async def run_seed() -> None:
    async with db_session.engine.begin() as conn:
        if settings.is_postgres:
            await conn.execute(text("CREATE EXTENSION IF NOT EXISTS pgcrypto"))
            await conn.execute(text("CREATE EXTENSION IF NOT EXISTS unaccent"))
            await conn.execute(text("CREATE EXTENSION IF NOT EXISTS pg_trgm"))
            await conn.execute(text("CREATE SEQUENCE IF NOT EXISTS mda_profile_seq_2026 START WITH 100 INCREMENT BY 1"))
        await conn.run_sync(Base.metadata.create_all)
        if settings.is_postgres:
            await conn.execute(text("CREATE INDEX IF NOT EXISTS idx_profiles_fullname_trgm ON admission_profiles USING gin (full_name_unaccent gin_trgm_ops)"))
            await conn.execute(text("CREATE INDEX IF NOT EXISTS idx_majors_name_trgm ON majors USING gin (name_unaccent gin_trgm_ops)"))
            await conn.execute(
                text(
                    """
                    CREATE OR REPLACE VIEW ocr_corrections AS
                    SELECT id AS score_id, document_id, profile_id, grade_level, subject_code, ocr_cn, confirmed_cn, cell_bbox
                    FROM transcript_scores WHERE is_edited = true
                    """
                )
            )
            await conn.execute(
                text(
                    """
                    CREATE MATERIALIZED VIEW IF NOT EXISTS mv_round_dashboard_stats AS
                    SELECT
                        p.round_id,
                        COUNT(DISTINCT p.id) AS total_profiles,
                        COUNT(DISTINCT p.id) FILTER (WHERE p.status = 'APPROVED') AS approved_count,
                        COUNT(DISTINCT p.id) FILTER (WHERE p.status IN ('SUBMITTED', 'REVIEWING')) AS pending_count,
                        COUNT(DISTINCT p.id) FILTER (WHERE p.status = 'NEED_UPDATE') AS need_update_count,
                        COUNT(DISTINCT p.id) FILTER (WHERE p.status IN ('REJECTED', 'PROPOSE_REJECT')) AS rejected_count,
                        COALESCE(ROUND(100.0 * COUNT(ts.id) FILTER (WHERE ts.is_edited = true) / NULLIF(COUNT(ts.id), 0), 2), 0.0) AS human_correction_rate
                    FROM admission_profiles p
                    LEFT JOIN transcript_scores ts ON ts.profile_id = p.id
                    GROUP BY p.round_id
                    """
                )
            )
            await conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS idx_mv_round_dashboard_stats_round ON mv_round_dashboard_stats (round_id)"))

    async with AsyncSessionLocal() as db:
        # 1. Roles & Permissions
        perm_objs: dict[str, Permission] = {}
        all_perms = sorted({p for perms in ROLE_PERMISSIONS_MATRIX.values() for p in perms})
        for pcode in all_perms:
            res = await db.execute(select(Permission).where(Permission.code == pcode))
            pobj = res.scalar_one_or_none()
            if not pobj:
                pobj = Permission(code=pcode, name=pcode.replace("_", " ").title())
                db.add(pobj)
                await db.flush()
            perm_objs[pcode] = pobj

        role_objs: dict[str, Role] = {}
        for rcode, (rname, rlevel) in ROLE_META.items():
            res = await db.execute(select(Role).where(Role.code == rcode))
            robj = res.scalar_one_or_none()
            if not robj:
                robj = Role(code=rcode, name=rname, level=rlevel)
                db.add(robj)
                await db.flush()
            role_objs[rcode] = robj
            for pcode in ROLE_PERMISSIONS_MATRIX.get(rcode, set()):
                pobj = perm_objs[pcode]
                rp_res = await db.execute(
                    select(RolePermission).where(
                        RolePermission.role_id == robj.id,
                        RolePermission.permission_id == pobj.id,
                    )
                )
                if not rp_res.scalar_one_or_none():
                    db.add(RolePermission(role_id=robj.id, permission_id=pobj.id))

        # 2. Admission Round
        rnd_res = await db.execute(select(AdmissionRound).where(AdmissionRound.code == "DOT1_2026"))
        rnd = rnd_res.scalar_one_or_none()
        if not rnd:
            now = datetime.now(timezone.utc)
            rnd = AdmissionRound(
                code="DOT1_2026",
                name="Đợt 1 - 2026",
                year=2026,
                start_at=now - timedelta(days=10),
                end_at=now + timedelta(days=90),
                status="OPEN",
                max_wishes=10,
            )
            db.add(rnd)
            await db.flush()

        # 3. Faculties
        fac_objs: dict[str, Faculty] = {}
        for fcode, fname in FACULTY_DEFS:
            res = await db.execute(select(Faculty).where(Faculty.code == fcode))
            fobj = res.scalar_one_or_none()
            if not fobj:
                fobj = Faculty(code=fcode, name=fname)
                db.add(fobj)
                await db.flush()
            fac_objs[fcode] = fobj

        # 4. Provinces, Communes, High Schools
        for pcode, pname, comms in PROVINCES_SEED:
            if not (await db.execute(select(Province).where(Province.code == pcode))).scalar_one_or_none():
                db.add(Province(code=pcode, name=pname))
            for ccode, cname in comms:
                if not (await db.execute(select(Commune).where(Commune.code == ccode))).scalar_one_or_none():
                    db.add(Commune(province_code=pcode, code=ccode, name=cname))

        for hcode, hname, pcode, pname, area in HIGH_SCHOOLS_SEED:
            if not (await db.execute(select(HighSchool).where(HighSchool.code == hcode))).scalar_one_or_none():
                db.add(
                    HighSchool(
                        code=hcode,
                        name=hname,
                        name_unaccent=remove_accents(hname),
                        province_code=pcode,
                        province_name=pname,
                        priority_area=area,
                    )
                )

        # 5. Combinations, Subjects, Priorities
        combo_data = json.loads((ROOT_DIR / "seed" / "combinations.json").read_text(encoding="utf-8"))
        subj_names: dict[str, str] = combo_data["subjects"]
        for scode, sname in subj_names.items():
            if not (await db.execute(select(Subject).where(Subject.code == scode))).scalar_one_or_none():
                db.add(Subject(code=scode, name=sname, aliases=[sname]))

        for ccode, scodes in combo_data["combinations"].items():
            if not (await db.execute(select(SubjectCombination).where(SubjectCombination.code == ccode))).scalar_one_or_none():
                desc = " - ".join(subj_names.get(s, s) for s in scodes)
                db.add(SubjectCombination(code=ccode, subject_codes=scodes, description=desc))

        for acode, pts in combo_data["priority"]["area"].items():
            if not (await db.execute(select(PriorityArea).where(PriorityArea.code == acode))).scalar_one_or_none():
                db.add(PriorityArea(code=acode, name=f"Khu vực {acode}", points=pts))

        group_labels = {"UT1": "Nhóm ưu tiên 1 (ĐT 01-04)", "UT2": "Nhóm ưu tiên 2 (ĐT 05-07)", "NONE": "Không thuộc đối tượng ưu tiên"}
        for gcode, pts in combo_data["priority"]["group"].items():
            if not (await db.execute(select(PriorityGroup).where(PriorityGroup.code == gcode))).scalar_one_or_none():
                db.add(PriorityGroup(code=gcode, name=group_labels.get(gcode, gcode), points=pts))

        # 6. 45 Majors
        majors_data = json.loads((ROOT_DIR / "seed" / "majors_2026.json").read_text(encoding="utf-8"))
        major_map: dict[str, Major] = {}
        for m in majors_data["majors"]:
            res = await db.execute(select(Major).where(Major.code == m["code"], Major.year == 2026))
            mobj = res.scalar_one_or_none()
            fcode = MAJOR_FACULTY_MAP.get(m["code"], "KT")
            if not mobj:
                mobj = Major(
                    stt=m["stt"],
                    code=m["code"],
                    name=m["name"],
                    name_unaccent=remove_accents(m["name"]),
                    quota=60 if m["code"].endswith("TL") else 90,
                    faculty_id=fac_objs[fcode].id,
                    round_id=rnd.id,
                    accepted_combinations=m["combos"],
                    benchmark_ref=m["benchmark"],
                    year=2026,
                    note="Chương trình tiên tiến" if m["code"].endswith("TL") else "",
                )
                db.add(mobj)
                await db.flush()
            major_map[m["code"]] = mobj

        # 7. Knowledge Docs (FAQ)
        faq_data = json.loads((ROOT_DIR / "seed" / "faq_seed.json").read_text(encoding="utf-8"))
        existing_docs = (await db.execute(select(KnowledgeDoc))).scalars().all()
        docs_by_title = {(doc.intent, doc.role_scope, doc.title): doc for doc in existing_docs}
        for item in faq_data["items"]:
            title = item["questions"][0].capitalize() if item.get("questions") else item["intent"]
            existing = docs_by_title.get((item["intent"], item["role"], title))
            if existing is not None:
                questions = list(dict.fromkeys([*(existing.questions or []), *item.get("questions", [])]))
                if questions != existing.questions:
                    existing.questions = questions
                continue
            ans = item["answer"]
            db.add(
                KnowledgeDoc(
                    intent=item["intent"],
                    role_scope=item["role"],
                    title=title,
                    questions=item.get("questions", []),
                    answer=ans,
                    needs_confirmation="[CẦN XÁC NHẬN]" in ans,
                    is_approved=True,
                    dynamic_source=item.get("dynamic_source"),
                )
            )

        # 8. Notification Templates
        templates = [
            ("SUBMIT_CONFIRM", "Xác nhận nộp hồ sơ", "EMAIL", "Xác nhận nộp hồ sơ xét tuyển MDA - {{ma_ho_so}}",
             "Chào {{ho_ten}},\nHồ sơ {{ma_ho_so}} của bạn đã được tiếp nhận thành công. Lưu ý tiếp tục đăng ký nguyện vọng trên Cổng Bộ GD&ĐT với mã trường MDA."),
            ("NEED_UPDATE", "Yêu cầu bổ sung hồ sơ", "EMAIL", "[MDA] Yêu cầu bổ sung hồ sơ {{ma_ho_so}}",
             "Chào {{ho_ten}},\nHồ sơ {{ma_ho_so}} cần được cập nhật/bổ sung vì lý do: {{ly_do}}.\nVui lòng đăng nhập Cổng xét tuyển MDA để chỉnh sửa và nộp lại."),
            ("ADMITTED_RESULT", "Thông báo kết quả sơ tuyển", "EMAIL", "[MDA] Kết quả sơ tuyển học bạ - {{ma_ho_so}}",
             "Chúc mừng {{ho_ten}} (Mã hồ sơ: {{ma_ho_so}}),\nBạn đã đủ điều kiện trúng tuyển sớm vào Trường Đại học Mỏ - Địa chất. Lý do/Chi tiết: {{ly_do}}."),
        ]
        for tcode, tname, tchan, tsub, tbody in templates:
            if not (await db.execute(select(NotificationTemplate).where(NotificationTemplate.code == tcode))).scalar_one_or_none():
                db.add(NotificationTemplate(code=tcode, name=tname, channel=tchan, subject=tsub, body=tbody))

        # 9. System Settings
        default_settings = {
            "alert_thresholds": {
                "name_similarity_min": 85.0,
                "low_confidence_threshold": 0.80,
                "formula_diff_max": 0.16,
                "phash_max_distance": 4,
            },
            "ai_advanced_enabled": {"enabled": settings.AI_ADVANCED_ENABLED},
        }
        for k, v in default_settings.items():
            if not (await db.execute(select(SystemSetting).where(SystemSetting.key == k))).scalar_one_or_none():
                db.add(SystemSetting(key=k, value=v))

        # 10. Demo Accounts for all 6 roles
        pw_hash = hash_password(settings.SEED_DEFAULT_PASSWORD)
        demo_users = [
            ("admin@mda.edu.vn", "0901000001", "Quản trị hệ thống MDA", "SUPER_ADMIN", [("ALL", "*")]),
            ("manager@mda.edu.vn", "0901000002", "Trưởng ban tuyển sinh MDA", "ADMISSION_MANAGER", [("ALL", "*")]),
            ("reviewer1@mda.edu.vn", "0901000003", "Cán bộ duyệt CNTT", "REVIEWER", [("FACULTY", "CNTT")]),
            ("reviewer2@mda.edu.vn", "0901000004", "Cán bộ duyệt tổng hợp", "REVIEWER", [("ALL", "*")]),
            ("support@mda.edu.vn", "0901000005", "Cán bộ hỗ trợ tuyển sinh", "SUPPORT", [("ALL", "*")]),
            ("thisinh@mda.edu.vn", "0988123456", "Nguyễn Minh Khôi", "CANDIDATE", []),
        ]
        user_objs: dict[str, User] = {}
        for email, phone, fname, rcode, scopes in demo_users:
            res = await db.execute(select(User).where(User.email == email))
            u = res.scalar_one_or_none()
            if not u:
                u = User(
                    email=email,
                    phone=encrypt_pii(phone),
                    phone_hash=hash_lookup(phone),
                    full_name=fname,
                    full_name_unaccent=remove_accents(fname),
                    password_hash=pw_hash,
                    is_active=True,
                )
                db.add(u)
                await db.flush()
                db.add(UserRole(user_id=u.id, role_id=role_objs[rcode].id))
                for stype, sval in scopes:
                    db.add(UserScope(user_id=u.id, scope_type=stype, scope_value=sval))
            user_objs[email] = u

        # 11. Sample Candidate Profiles for realistic staff portal demo
        sample_candidates = [
            ("MDA26-000001", "001208000111", "Nguyễn Minh Khôi", "thisinh@mda.edu.vn", "0988123456", "SUBMITTED", "KV3", "NONE", [("7480201", "A01"), ("7460108", "A01")], 8.4),
            ("MDA26-000002", "001208000222", "Trần Thảo Linh", "linh.tt@example.com", "0988123002", "SUBMITTED", "KV2-NT", "NONE", [("7340101", "D01"), ("7340301", "D01")], 8.6),
            ("MDA26-000003", "001208000333", "Lê Hoàng Nam", "nam.lh@example.com", "0988123003", "APPROVED", "KV1", "UT2", [("7520201", "A00"), ("7520103", "A00")], 8.8),
            ("MDA26-000004", "001208000444", "Phạm Gia Huy", "huy.pg@example.com", "0988123004", "NEED_UPDATE", "KV2", "NONE", [("7520604", "A00")], 7.5),
        ]
        for idx, (pcode, cccd, fname, email, phone, st, area, grp, wishes_spec, base_score) in enumerate(sample_candidates):
            exists = (await db.execute(select(AdmissionProfile).where(AdmissionProfile.profile_code == pcode))).scalar_one_or_none()
            if exists:
                continue
            uid = user_objs["thisinh@mda.edu.vn"].id if email == "thisinh@mda.edu.vn" else user_objs["thisinh@mda.edu.vn"].id
            if email != "thisinh@mda.edu.vn":
                cu = User(
                    email=email,
                    phone=encrypt_pii(phone),
                    phone_hash=hash_lookup(phone),
                    full_name=fname,
                    full_name_unaccent=remove_accents(fname),
                    password_hash=pw_hash,
                )
                db.add(cu)
                await db.flush()
                db.add(UserRole(user_id=cu.id, role_id=role_objs["CANDIDATE"].id))
                uid = cu.id

            prof = AdmissionProfile(
                user_id=uid,
                round_id=rnd.id,
                profile_code=pcode,
                full_name=fname,
                full_name_unaccent=remove_accents(fname),
                dob="2008-05-15",
                gender="Nam" if idx != 1 else "Nữ",
                cccd_encrypted=encrypt_pii(cccd),
                cccd_hash=hash_lookup(cccd),
                ethnicity="Kinh",
                phone_encrypted=encrypt_pii(phone),
                parent_phone_encrypted=encrypt_pii("0912000111"),
                email=email,
                province_code="01",
                province_name="Thành phố Hà Nội",
                commune_code="01001",
                commune_name="Phường Đông Ngạc",
                address_detail="Số 18 Phố Viên",
                high_school_10_code="01001",
                high_school_10_name="THPT Chu Văn An - Hà Nội",
                high_school_11_code="01001",
                high_school_11_name="THPT Chu Văn An - Hà Nội",
                high_school_12_code="01001",
                high_school_12_name="THPT Chu Văn An - Hà Nội",
                priority_area=area,
                priority_group=grp,
                graduation_year=2026,
                conduct_10="Tốt",
                conduct_11="Tốt",
                conduct_12="Tốt",
                status=st,
                current_step=5,
                declaration_accepted=True,
                reviewer_note="Ảnh học bạ lớp 12 bị mờ, vui lòng chụp lại rõ nét." if st == "NEED_UPDATE" else "",
                submitted_at=datetime.now(timezone.utc) - timedelta(days=idx),
            )
            db.add(prof)
            await db.flush()

            scores_by_grade: dict[int, dict[str, float]] = {10: {}, 11: {}, 12: {}}
            for grade in (10, 11, 12):
                doc = TranscriptDocument(
                    profile_id=prof.id,
                    grade_level=grade,
                    object_key=f"demo/{pcode}/grade_{grade}.jpg",
                    ocr_student_name="Nguyễn Văn Sai Tên" if pcode == "MDA26-000004" and grade == 12 else fname,
                    ocr_class_name=f"{grade}A1",
                    ocr_grade_level=grade,
                    name_bbox=[0.18, 0.085, 0.40, 0.042],
                    class_bbox=[0.68, 0.085, 0.14, 0.042],
                    model_version="mock-v1.0",
                )
                db.add(doc)
                await db.flush()
                for s_idx, (scode, sname) in enumerate(SUBJECT_DISPLAY_NAMES.items()):
                    val = round(min(9.8, max(6.0, base_score + (grade - 11) * 0.15)), 1)
                    edited = (pcode == "MDA26-000002" and grade == 12 and scode == "TOAN")
                    ocr_v = round(val - 0.5, 1) if edited else val
                    row_y = round(0.23 + s_idx * 0.052, 4)
                    db.add(
                        TranscriptScore(
                            profile_id=prof.id,
                            document_id=doc.id,
                            grade_level=grade,
                            subject_code=scode,
                            raw_name=sname,
                            ocr_hk1=ocr_v,
                            ocr_hk2=ocr_v,
                            ocr_cn=ocr_v,
                            confirmed_hk1=val,
                            confirmed_hk2=val,
                            confirmed_cn=val,
                            conf=0.72 if (pcode == "MDA26-000004" and scode == "TOAN") else 0.96,
                            cell_bbox=[0.78, row_y, 0.13, 0.046],
                            hk1_bbox=[0.50, row_y, 0.11, 0.046],
                            hk2_bbox=[0.64, row_y, 0.11, 0.046],
                            is_edited=edited,
                        )
                    )
                    scores_by_grade[grade][scode] = val
                try:
                    demo_jpg = _make_demo_transcript_bytes(doc.ocr_student_name or fname, f"{grade}A1", scores_by_grade[grade])
                    storage_service.put_bytes(doc.object_key, demo_jpg, content_type="image/jpeg")
                except Exception:
                    pass

            avgs = calc_subject_averages(scores_by_grade)
            for w_idx, (mcode, ccode) in enumerate(wishes_spec, start=1):
                res_c = calc_combination_score(ccode, avgs, area, grp, "Tốt", "Tốt", "Tốt")
                if res_c:
                    bench = major_map[mcode].benchmark_ref if mcode in major_map else 20.0
                    db.add(
                        ApplicationWish(
                            profile_id=prof.id,
                            priority_order=w_idx,
                            major_code=mcode,
                            combo_code=ccode,
                            three_subject_score=res_c.three_subject_score,
                            priority_score=res_c.priority_score,
                            total_score=res_c.total_score,
                            math_avg=res_c.math_avg,
                            is_eligible=res_c.is_eligible,
                            probability_label=get_probability_label(res_c.total_score, bench, res_c.is_eligible),
                        )
                    )
            await db.flush()
            await recompute_profile_alerts(db, prof)

        await db.commit()
        if settings.is_postgres:
            async with db_session.engine.begin() as conn:
                await conn.execute(text("REFRESH MATERIALIZED VIEW mv_round_dashboard_stats"))
        print("Seed completed successfully! Default demo password:", settings.SEED_DEFAULT_PASSWORD)


if __name__ == "__main__":
    asyncio.run(run_seed())
