import asyncio
import os

from sqlalchemy import func, select, text

import app.db.session as db_session
from app.core.config import settings
from app.core.storage import storage_service
from app.db.session import AsyncSessionLocal, Base
from app.models.admission import AdmissionProfile
from app.models.catalog import Major
from app.ocr.preprocess import normalize_document_to_jpeg

_bg_seed_task: asyncio.Task | None = None


async def _deploy_25_profiles_bg() -> None:
    try:
        from scripts.deploy_25_test_profiles import deploy_all_25_images

        print("[CloudBootstrap] Đang chạy nền nạp 13 bộ hồ sơ học sinh (25 ảnh thật) qua 3 Model OCR...")
        await deploy_all_25_images()
        print("[CloudBootstrap] Hoàn tất nạp 13 bộ hồ sơ học sinh (25 ảnh thật)!")
    except Exception as exc:
        print(f"[CloudBootstrap] Lỗi khi nạp nền 25 ảnh thật: {exc}")


async def ensure_cloud_ready() -> None:
    """
    Khi chạy trên Cloud (Hugging Face Spaces + Supabase PostgreSQL):
    1. Tự động khôi phục 25 ảnh học bạ thật vào storage_data/real25 nếu container vừa khởi động lại.
    2. Kiểm tra kết nối Supabase PostgreSQL; nếu sai mật khẩu hoặc chưa thay [YOUR-DATABASE-PASSWORD]
       thì tự động chuyển nóng sang SQLite dự phòng để Space luôn Running 100%.
    3. Khởi tạo bảng & nạp ngay 45 ngành HUMG, 34 tổ hợp, 28 FAQ (~1 giây), sau đó nạp nền 25 ảnh thật.
    """
    global _bg_seed_task
    from scripts.deploy_25_test_profiles import REAL_STUDENTS, TEST_IMG_DIR
    from scripts.seed import run_seed

    # 1. Đảm bảo 25 ảnh học bạ thật luôn có sẵn trong kho local của container
    if storage_service.backend == "local" and TEST_IMG_DIR.exists():
        for spec in REAL_STUDENTS:
            for grade, fname in spec["files"].items():
                obj_key = f"real25/{spec['profile_code']}/lop{grade}_{fname}"
                if not storage_service.exists(obj_key):
                    src = TEST_IMG_DIR / fname
                    if src.exists():
                        jpg_bytes = normalize_document_to_jpeg(src.read_bytes())
                        storage_service.put_bytes(obj_key, jpg_bytes, content_type="image/jpeg")

    if os.getenv("AUTO_SEED_CLOUD", "false").strip().lower() not in ("1", "true", "yes"):
        return

    # 2. Kiểm tra kết nối Database (Supabase PostgreSQL -> tự động fallback SQLite nếu sai password)
    if settings.is_postgres:
        if "YOUR-DATABASE-PASSWORD" in settings.DATABASE_URL.upper():
            fb_url = db_session.activate_sqlite_fallback()
            print(
                "[CloudBootstrap] DATABASE_URL còn chứa [YOUR-DATABASE-PASSWORD] -> "
                f"Đã tự động chuyển sang SQLite nội bộ ({fb_url}) để hệ thống hoạt động ngay!"
            )
        else:
            try:
                async with db_session.engine.begin() as conn:
                    await conn.execute(text("SELECT 1"))
                print("[CloudBootstrap] Đã kết nối thành công tới Supabase PostgreSQL!")
            except Exception as pg_exc:
                fb_url = db_session.activate_sqlite_fallback()
                print(
                    f"[CloudBootstrap] Không thể đăng nhập Supabase ({pg_exc}) -> "
                    f"Đã tự động chuyển sang SQLite nội bộ ({fb_url}) để hệ thống hoạt động ngay!"
                )

    # 3. Tạo bảng & nạp danh mục 45 ngành + 13 bộ hồ sơ học sinh
    try:
        async with db_session.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

        async with AsyncSessionLocal() as db:
            m_count = (await db.execute(select(func.count(Major.id)))).scalar() or 0
            p_count = (
                await db.execute(
                    select(func.count(AdmissionProfile.id)).where(
                        AdmissionProfile.profile_code == "MDA26-250001"
                    )
                )
            ).scalar() or 0
            need_catalog = m_count < 40
            need_profiles = p_count == 0

        if need_catalog:
            print("[CloudBootstrap] Đang nạp 45 ngành HUMG, 34 tổ hợp, 28 FAQ...")
            await run_seed()

        if need_profiles and TEST_IMG_DIR.exists():
            _bg_seed_task = asyncio.create_task(_deploy_25_profiles_bg())
    except Exception as exc:
        print(f"[CloudBootstrap] Cảnh báo khi khởi tạo dữ liệu: {exc}")
