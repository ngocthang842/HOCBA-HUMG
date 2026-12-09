"""
Nạp trọn bộ 25 ảnh học bạ thật từ Tap_Test_Chot_25_Anh thành 13 bộ hồ sơ học sinh hoàn chỉnh
(6 bộ đủ 3 năm Lớp 10-11-12 + 7 bộ đơn lẻ) chạy trực tiếp qua PaddleProvider (3 model đã train).
"""
import asyncio
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import delete, select

from app.core.config import settings
from app.core.security import encrypt_pii, hash_lookup, hash_password
from app.core.storage import storage_service
from app.core.vn_text import remove_accents
from app.db.session import AsyncSessionLocal
from app.models import (
    AdmissionProfile,
    AdmissionRound,
    ApplicationWish,
    Major,
    OcrJob,
    Role,
    SubjectCombination,
    TranscriptDocument,
    TranscriptScore,
    User,
    UserRole,
)
from app.ocr.paddle_provider import PaddleProvider
from app.ocr.preprocess import normalize_document_to_jpeg
from app.scoring import calc_combination_score, calc_subject_averages, get_probability_label
from app.services.alerts import compute_image_phash, recompute_profile_alerts

_LOCAL_BUNDLED_25 = Path(__file__).resolve().parents[1] / "seed_images_25"
_EXTERNAL_PKG_25 = Path(
    r"C:\Hệ thống học bạ\HocBa_NhanDien_Package\HocBa_NhanDien_Package\Tap_Test_Chot_25_Anh"
)
TEST_IMG_DIR = _LOCAL_BUNDLED_25 if _LOCAL_BUNDLED_25.exists() else _EXTERNAL_PKG_25

# 13 học sinh gom đúng toàn bộ 25 ảnh test (6 bộ 3 lớp = 18 ảnh + 7 bộ 1 lớp = 7 ảnh -> tổng 25 ảnh)
REAL_STUDENTS = [
    {
        "profile_code": "MDA26-250001",
        "email": "thisinh@mda.edu.vn",
        "full_name": "Đinh Vân Anh",
        "gender": "Nữ",
        "dob": "2008-03-14",
        "cccd": "001308025001",
        "phone": "0988250001",
        "area": "KV2",
        "group": "NONE",
        "hs_code": "36001",
        "hs_name": "THPT Lê Hồng Phong - Nam Định",
        "status": "SUBMITTED",
        "step": 2,
        "files": {10: "KL_DVA_10.jpg", 11: "KL_DVA_11.jpg", 12: "KL_DVA_12.jpg"},
        "wishes": [("7480201", "A00"), ("7480201TL", "A01")],
        "edit_demo": None,
    },
    {
        "profile_code": "MDA26-250002",
        "email": "yen.nq@mda.edu.vn",
        "full_name": "Ngô Quang Yên",
        "gender": "Nam",
        "dob": "2008-07-22",
        "cccd": "001208025002",
        "phone": "0988250002",
        "area": "KV2-NT",
        "group": "NONE",
        "hs_code": "30002",
        "hs_name": "THPT Cẩm Giàng - Hải Dương",
        "status": "SUBMITTED",
        "step": 2,
        "files": {10: "NQY_10.jpg", 11: "NQY_11.jpg", 12: "NQY_12.jpg"},
        "wishes": [("7520601TL", "A01"), ("7480206", "A01")],
        "edit_demo": None,
    },
    {
        "profile_code": "MDA26-250003",
        "email": "hung.pnt@mda.edu.vn",
        "full_name": "Phan Nguyễn Thành Hưng",
        "gender": "Nam",
        "dob": "2008-01-19",
        "cccd": "022208025003",
        "phone": "0988250003",
        "area": "KV2",
        "group": "NONE",
        "hs_code": "22001",
        "hs_name": "THPT Hòn Gai - Quảng Ninh",
        "status": "APPROVED",
        "step": 5,
        "files": {10: "QHQN_PNTH_10.jpg", 11: "QHQN_PNTH_11.jpg", 12: "QHQN_PNTH_12.jpg"},
        "wishes": [("7520201", "A00"), ("7520216TL", "A01")],
        "edit_demo": None,
    },
    {
        "profile_code": "MDA26-250004",
        "email": "ngan.np@mda.edu.vn",
        "full_name": "Nguyễn Phương Ngân",
        "gender": "Nữ",
        "dob": "2008-09-05",
        "cccd": "036308025004",
        "phone": "0988250004",
        "area": "KV2-NT",
        "group": "NONE",
        "hs_code": "36002",
        "hs_name": "THPT A Hải Hậu - Nam Định",
        "status": "SUBMITTED",
        "step": 2,
        "files": {10: "NPN_L10.jpg", 11: "NPN_L11.jpg", 12: "NPN_L12.jpg"},
        "wishes": [("7340201", "D01"), ("7340101", "D01")],
        # Minh họa 1 ô thí sinh sửa tay (+0.4đ môn Toán lớp 12) để thầy xem nhãn vàng 'Bản đọc: X.X' & cảnh báo hậu kiểm
        "edit_demo": (12, "TOAN", 9.3),
    },
    {
        "profile_code": "MDA26-250005",
        "email": "nam.nd@mda.edu.vn",
        "full_name": "Nguyễn Đăng Nam",
        "gender": "Nam",
        "dob": "2008-11-10",
        "cccd": "001208025005",
        "phone": "0988250005",
        "area": "KV3",
        "group": "NONE",
        "hs_code": "01003",
        "hs_name": "THPT Xuân Đỉnh - Hà Nội",
        "status": "SUBMITTED",
        "step": 2,
        "files": {10: "NDN_10.jpg", 11: "NDN_11.jpg", 12: "NDN_12.jpg"},
        "wishes": [("7520501", "D01"), ("7850101", "D01")],
        "edit_demo": None,
    },
    {
        "profile_code": "MDA26-250006",
        "email": "doanh.nt@mda.edu.vn",
        "full_name": "Nguyễn Thành Doanh",
        "gender": "Nam",
        "dob": "2008-04-27",
        "cccd": "040208025006",
        "phone": "0988250006",
        "area": "KV2",
        "group": "NONE",
        "hs_code": "40001",
        "hs_name": "THPT Huỳnh Thúc Kháng - Nghệ An",
        "status": "SUBMITTED",
        "step": 2,
        "files": {10: "NTD_10.jpg", 11: "NTD_11.jpg", 12: "NTD_12.jpg"},
        "wishes": [("7520103", "A00"), ("7510402", "A00")],
        "edit_demo": None,
    },
    # 7 hồ sơ đơn lẻ (bao phủ nốt 7/25 ảnh còn lại)
    {
        "profile_code": "MDA26-250007",
        "email": "nhi.nty@mda.edu.vn",
        "full_name": "Nguyễn Thị Yến Nhi",
        "gender": "Nữ",
        "dob": "2008-06-18",
        "cccd": "001308025007",
        "phone": "0988250007",
        "area": "KV3",
        "group": "NONE",
        "hs_code": "01001",
        "hs_name": "THPT Chu Văn An - Hà Nội",
        "status": "SUBMITTED",
        "step": 2,
        "files": {12: "DL3_NTYN_12.jpg"},
        "wishes": [("7340101", "D01")],
        "edit_demo": None,
    },
    {
        "profile_code": "MDA26-250008",
        "email": "dung.nt@mda.edu.vn",
        "full_name": "Nguyễn Tấn Dũng",
        "gender": "Nam",
        "dob": "2008-02-12",
        "cccd": "022208025008",
        "phone": "0988250008",
        "area": "KV2",
        "group": "NONE",
        "hs_code": "22002",
        "hs_name": "THPT Cẩm Phả - Quảng Ninh",
        "status": "SUBMITTED",
        "step": 2,
        "files": {12: "NTD_12B.jpg"},
        "wishes": [("7460108", "A01")],
        "edit_demo": None,
    },
    {
        "profile_code": "MDA26-250009",
        "email": "anh.tvt@mda.edu.vn",
        "full_name": "Trần Văn Tuấn Anh",
        "gender": "Nam",
        "dob": "2008-08-30",
        "cccd": "030208025009",
        "phone": "0988250009",
        "area": "KV2",
        "group": "NONE",
        "hs_code": "30001",
        "hs_name": "THPT Chuyên Nguyễn Trãi - Hải Dương",
        "status": "SUBMITTED",
        "step": 2,
        "files": {12: "TPK_TVTA_12.jpg"},
        "wishes": [("7520301", "A00")],
        "edit_demo": None,
    },
    {
        "profile_code": "MDA26-250010",
        "email": "ngoc.tnm@mda.edu.vn",
        "full_name": "Trần Nguyên Minh Ngọc",
        "gender": "Nữ",
        "dob": "2008-12-03",
        "cccd": "001308025010",
        "phone": "0988250010",
        "area": "KV3",
        "group": "NONE",
        "hs_code": "01002",
        "hs_name": "THPT Nguyễn Thị Minh Khai - Hà Nội",
        "status": "SUBMITTED",
        "step": 2,
        "files": {11: "TNMN_11.jpg"},
        "wishes": [("7220201", "D01")],
        "edit_demo": None,
    },
    {
        "profile_code": "MDA26-250011",
        "email": "trang.dtt@mda.edu.vn",
        "full_name": "Đỗ Thị Thùy Trang",
        "gender": "Nữ",
        "dob": "2008-05-25",
        "cccd": "001308025011",
        "phone": "0988250011",
        "area": "KV2-NT",
        "group": "NONE",
        "hs_code": "01004",
        "hs_name": "THPT Cổ Loa - Đông Anh - Hà Nội",
        "status": "SUBMITTED",
        "step": 2,
        "files": {11: "VCVB_DTTT_11.jpg"},
        "wishes": [("7340301", "D01")],
        "edit_demo": None,
    },
    {
        "profile_code": "MDA26-250012",
        "email": "thien.lh@mda.edu.vn",
        "full_name": "Lê Hùng Thiên",
        "gender": "Nam",
        "dob": "2008-10-09",
        "cccd": "010208025012",
        "phone": "0988250012",
        "area": "KV1",
        "group": "NONE",
        "hs_code": "10001",
        "hs_name": "THPT Số 1 TP Lào Cai",
        "status": "SUBMITTED",
        "step": 2,
        "files": {10: "LL_LHT_10.jpg"},
        "wishes": [("7580204", "A01")],
        "edit_demo": None,
    },
    {
        "profile_code": "MDA26-250013",
        "email": "anh.ptq@mda.edu.vn",
        "full_name": "Phạm Thị Quỳnh Anh",
        "gender": "Nữ",
        "dob": "2008-04-02",
        "cccd": "022308025013",
        "phone": "0988250013",
        "area": "KV2",
        "group": "NONE",
        "hs_code": "22001",
        "hs_name": "THPT Hòn Gai - Quảng Ninh",
        "status": "SUBMITTED",
        "step": 2,
        "files": {10: "PTQA_10.jpg"},
        "wishes": [("7810105", "D01")],
        "edit_demo": None,
    },
]


async def deploy_all_25_images() -> None:
    provider = PaddleProvider()
    pw_hash = hash_password(settings.SEED_DEFAULT_PASSWORD)

    async with AsyncSessionLocal() as db:
        rnd = (
            await db.execute(select(AdmissionRound).where(AdmissionRound.code == "DOT1_2026"))
        ).scalar_one()
        cand_role = (await db.execute(select(Role).where(Role.code == "CANDIDATE"))).scalar_one()
        majors_res = (await db.execute(select(Major))).scalars().all()
        major_map = {m.code: m for m in majors_res}
        combos_res = (await db.execute(select(SubjectCombination))).scalars().all()
        cmap = {c.code: c.subject_codes for c in combos_res}

        # Xóa các hồ sơ giả lập vẽ bằng PIL cũ (MDA26-000001..000004) và hồ sơ nháp cũ để dữ liệu sạch 100% ảnh thật
        old_profiles = (await db.execute(select(AdmissionProfile))).scalars().all()
        for op in old_profiles:
            await db.delete(op)
        await db.flush()

        total_imgs = 0
        for idx, spec in enumerate(REAL_STUDENTS):
            user = (
                await db.execute(select(User).where(User.email == spec["email"]))
            ).scalar_one_or_none()
            if not user:
                user = User(
                    email=spec["email"],
                    phone=encrypt_pii(spec["phone"]),
                    phone_hash=hash_lookup(spec["phone"]),
                    full_name=spec["full_name"],
                    full_name_unaccent=remove_accents(spec["full_name"]),
                    password_hash=pw_hash,
                    is_active=True,
                )
                db.add(user)
                await db.flush()
                db.add(UserRole(user_id=user.id, role_id=cand_role.id))
            else:
                user.full_name = spec["full_name"]
                user.full_name_unaccent = remove_accents(spec["full_name"])

            prof = AdmissionProfile(
                user_id=user.id,
                round_id=rnd.id,
                profile_code=spec["profile_code"],
                full_name=spec["full_name"],
                full_name_unaccent=remove_accents(spec["full_name"]),
                dob=spec["dob"],
                gender=spec["gender"],
                cccd_encrypted=encrypt_pii(spec["cccd"]),
                cccd_hash=hash_lookup(spec["cccd"]),
                ethnicity="Kinh",
                phone_encrypted=encrypt_pii(spec["phone"]),
                parent_phone_encrypted=encrypt_pii("0912888999"),
                email=spec["email"],
                province_code=spec["hs_code"][:2],
                province_name="Thành phố Hà Nội" if spec["hs_code"].startswith("01") else "Tỉnh / Thành phố",
                commune_code="01001",
                commune_name="Phường Đông Ngạc",
                address_detail="Khu phố 2",
                high_school_10_code=spec["hs_code"],
                high_school_10_name=spec["hs_name"],
                high_school_11_code=spec["hs_code"],
                high_school_11_name=spec["hs_name"],
                high_school_12_code=spec["hs_code"],
                high_school_12_name=spec["hs_name"],
                priority_area=spec["area"],
                priority_group=spec["group"],
                graduation_year=2026,
                conduct_10="Tốt",
                conduct_11="Tốt",
                conduct_12="Tốt",
                status=spec["status"],
                current_step=spec["step"],
                declaration_accepted=True,
                submitted_at=datetime.now(timezone.utc) - timedelta(hours=idx * 2),
            )
            db.add(prof)
            await db.flush()

            scores_by_grade: dict[int, dict[str, float]] = {10: {}, 11: {}, 12: {}}
            for grade, fname in sorted(spec["files"].items()):
                img_path = TEST_IMG_DIR / fname
                jpg_bytes = normalize_document_to_jpeg(img_path.read_bytes())
                obj_key = f"real25/{spec['profile_code']}/lop{grade}_{fname}"
                storage_service.put_bytes(obj_key, jpg_bytes, content_type="image/jpeg")

                ocr_res = provider.extract(jpg_bytes, hint_name=spec["full_name"], hint_grade=grade)
                total_imgs += 1

                doc = TranscriptDocument(
                    profile_id=prof.id,
                    grade_level=grade,
                    object_key=obj_key,
                    phash=compute_image_phash(jpg_bytes),
                    ocr_student_name=ocr_res.student_name,
                    ocr_class_name=ocr_res.class_name,
                    ocr_grade_level=ocr_res.grade_level,
                    boxes_json=[b.model_dump() for b in ocr_res.boxes],
                    name_bbox=ocr_res.student_name_bbox,
                    class_bbox=ocr_res.class_bbox,
                    model_version=ocr_res.model_version,
                    manual_entry=False,
                )
                db.add(doc)
                await db.flush()

                db.add(
                    OcrJob(
                        document_id=doc.id,
                        status="done",
                        model_version=ocr_res.model_version,
                        elapsed_ms=ocr_res.elapsed_ms,
                        finished_at=datetime.now(timezone.utc),
                    )
                )

                for s in ocr_res.subjects:
                    conf_cn = s.cn
                    is_ed = False
                    if (
                        spec["edit_demo"]
                        and spec["edit_demo"][0] == grade
                        and spec["edit_demo"][1] == s.code
                        and s.cn is not None
                    ):
                        conf_cn = spec["edit_demo"][2]
                        is_ed = True

                    db.add(
                        TranscriptScore(
                            profile_id=prof.id,
                            document_id=doc.id,
                            grade_level=grade,
                            subject_code=s.code,
                            raw_name=s.raw_name,
                            ocr_hk1=s.hk1,
                            ocr_hk2=s.hk2,
                            ocr_cn=s.cn,
                            confirmed_hk1=s.hk1,
                            confirmed_hk2=s.hk2,
                            confirmed_cn=conf_cn,
                            conf=s.conf,
                            cell_bbox=s.cell_bbox,
                            hk1_bbox=s.hk1_bbox,
                            hk2_bbox=s.hk2_bbox,
                            is_edited=is_ed,
                        )
                    )
                    if conf_cn is not None:
                        scores_by_grade[grade][s.code] = conf_cn

                print(
                    f"  [{total_imgs:02d}/25] {spec['profile_code']} ({spec['full_name']}) - Lớp {grade} ({fname}): "
                    f"{len(ocr_res.subjects)} môn, {ocr_res.elapsed_ms} ms"
                )

            avgs = calc_subject_averages(scores_by_grade)
            for w_idx, (mcode, ccode) in enumerate(spec["wishes"], start=1):
                res_c = calc_combination_score(
                    ccode,
                    avgs,
                    spec["area"],
                    spec["group"],
                    "Tốt",
                    "Tốt",
                    "Tốt",
                    combinations_map=cmap,
                )
                m = major_map.get(mcode)
                bench = m.benchmark_ref if m else 20.0
                if res_c:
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
                            probability_label=get_probability_label(
                                res_c.total_score, bench, res_c.is_eligible
                            ),
                        )
                    )
                else:
                    db.add(
                        ApplicationWish(
                            profile_id=prof.id,
                            priority_order=w_idx,
                            major_code=mcode,
                            combo_code=ccode,
                        )
                    )

            await db.flush()
            await recompute_profile_alerts(db, prof)

        await db.commit()
        print(f"DEPLOYED_ALL_{total_imgs}_IMAGES_INTO_{len(REAL_STUDENTS)}_PROFILES_OK")


if __name__ == "__main__":
    asyncio.run(deploy_all_25_images())
