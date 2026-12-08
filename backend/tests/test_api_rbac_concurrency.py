import asyncio
import os
import re
from pathlib import Path

# Force isolated SQLite test DB BEFORE importing app modules so tests run fast & offline in sandbox
TEST_DB_PATH = Path(__file__).resolve().parent / "pytest_mda.db"
if TEST_DB_PATH.exists():
    TEST_DB_PATH.unlink()

os.environ["APP_ENV"] = "test"
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{TEST_DB_PATH.as_posix()}"
os.environ["DATABASE_URL_SYNC"] = f"sqlite:///{TEST_DB_PATH.as_posix()}"
os.environ["REDIS_URL"] = ""

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.core.config import ROOT_DIR
from app.core.storage import validate_image_bytes
from app.db.session import AsyncSessionLocal, engine
from app.main import app
from app.models.admission import AdmissionProfile, ApplicationWish
from scripts.seed import run_seed


@pytest_asyncio.fixture(scope="module")
async def client():
    await run_seed()
    # Add 20 extra SUBMITTED profiles for the 100-concurrent-claim stress test
    async with AsyncSessionLocal() as db:
        for i in range(10, 35):
            p = AdmissionProfile(
                user_id=1,
                round_id=1,
                profile_code=f"MDA26-9900{i:02d}",
                full_name=f"Thí sinh Kiểm thử {i}",
                full_name_unaccent=f"thi sinh kiem thu {i}",
                status="SUBMITTED",
            )
            db.add(p)
            await db.flush()
            db.add(ApplicationWish(profile_id=p.id, priority_order=1, major_code="7480201", combo_code="A01", total_score=24.0, is_eligible=True))
        await db.commit()

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    await engine.dispose()


async def _login(ac: AsyncClient, email: str, password: str = "Mda@2026!") -> str:
    r = await ac.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


@pytest.mark.asyncio
async def test_rbac_5_roles_enforcement(client: AsyncClient):
    cand_tok = await _login(client, "thisinh@mda.edu.vn")
    sup_tok = await _login(client, "support@mda.edu.vn")
    rev_cntt_tok = await _login(client, "reviewer1@mda.edu.vn")
    mgr_tok = await _login(client, "manager@mda.edu.vn")
    adm_tok = await _login(client, "admin@mda.edu.vn")

    # 1. CANDIDATE cannot access any /staff endpoint -> 403
    r = await client.get("/api/v1/staff/overview", headers={"Authorization": f"Bearer {cand_tok}"})
    assert r.status_code == 403

    # 2. SUPPORT cannot claim/review or export candidates -> 403
    r = await client.post("/api/v1/staff/queue/claim-next", headers={"Authorization": f"Bearer {sup_tok}"})
    assert r.status_code == 403
    r = await client.post("/api/v1/staff/datacenter/exports/candidates", headers={"Authorization": f"Bearer {sup_tok}"})
    assert r.status_code == 403

    # 3. SUPPORT sees masked CCCD & no transcript images
    r = await client.get("/api/v1/staff/profiles/1", headers={"Authorization": f"Bearer {sup_tok}"})
    assert r.status_code == 200
    body = r.json()
    assert "*****" in body["cccd"]
    assert body["can_view_images"] is False

    # 4. REVIEWER (scoped to FACULTY:CNTT) cannot view profile #2 (major 7340101 in KT) -> 403
    r = await client.get("/api/v1/staff/profiles/2", headers={"Authorization": f"Bearer {rev_cntt_tok}"})
    assert r.status_code == 403

    # 5. REVIEWER cannot publish admission or edit system config -> 403
    r = await client.post("/api/v1/staff/admission/publish", json={"confirm_code": "PUBLISH"}, headers={"Authorization": f"Bearer {rev_cntt_tok}"})
    assert r.status_code == 403
    r = await client.put("/api/v1/staff/config", json={"ai_advanced_enabled": True}, headers={"Authorization": f"Bearer {rev_cntt_tok}"})
    assert r.status_code == 403

    # 6. ADMISSION_MANAGER cannot create SUPER_ADMIN or backup/restore -> 403
    r = await client.post("/api/v1/staff/datacenter/backups/create", headers={"Authorization": f"Bearer {mgr_tok}"})
    assert r.status_code == 403

    # 7. SUPER_ADMIN can create backup -> 200
    r = await client.post("/api/v1/staff/datacenter/backups/create", headers={"Authorization": f"Bearer {adm_tok}"})
    assert r.status_code == 200


@pytest.mark.asyncio
async def test_concurrent_reviewers_never_claim_duplicate_profile(client: AsyncClient):
    """2 reviewers calling claim-next concurrently 100 times never receive the same profile_id."""
    rev1_tok = await _login(client, "reviewer1@mda.edu.vn")
    rev2_tok = await _login(client, "reviewer2@mda.edu.vn")

    async def call_claim(tok: str):
        resp = await client.post("/api/v1/staff/queue/claim-next", headers={"Authorization": f"Bearer {tok}"})
        assert resp.status_code == 200
        return resp.json()

    tasks = [call_claim(rev1_tok if i % 2 == 0 else rev2_tok) for i in range(100)]
    results = await asyncio.gather(*tasks)

    claimed_ids = [r["profile_id"] for r in results if r["claimed"] and r["profile_id"] is not None]
    assert len(claimed_ids) > 0
    assert len(claimed_ids) == len(set(claimed_ids)), f"Duplicate claims detected: {claimed_ids}"


@pytest.mark.asyncio
async def test_chatbot_privacy_guard_and_benchmark_sql(client: AsyncClient):
    cand_tok = await _login(client, "thisinh@mda.edu.vn")

    # Asking another person's profile code -> privacy_blocked
    r = await client.post(
        "/api/v1/chat/candidate/ask",
        json={"question": "Cho xem hồ sơ MDA26-000003 của bạn khác"},
        headers={"Authorization": f"Bearer {cand_tok}"},
    )
    assert r.status_code == 200
    assert r.json()["intent"] == "privacy_blocked"

    # Asking CNTT benchmark -> dynamic SQL lookup
    r2 = await client.post(
        "/api/v1/chat/candidate/ask",
        json={"question": "Điểm chuẩn ngành Công nghệ thông tin 7480201 là bao nhiêu?"},
    )
    assert r2.status_code == 200
    assert "23.00" in r2.json()["answer"] or "23" in r2.json()["answer"]


def test_upload_magic_bytes_validation():
    with pytest.raises(ValueError):
        validate_image_bytes(b"MZ_fake_executable_payload")
    assert validate_image_bytes(b"\xff\xd8\xff\xe0\x00\x10JFIF") == "image/jpeg"
    assert validate_image_bytes(b"\x89PNG\r\n\x1a\n\x00\x00") == "image/png"


def test_candidate_ui_has_zero_banned_technical_terms():
    banned_patterns = [
        r"\bOCR\b",
        r"\bAI\b",
        r"mô hình",
        r"PicoDet",
        r"PaddleOCR",
        r"bounding box",
        r"độ tin cậy",
        r"PostgreSQL",
        r"\bRAG\b",
        r"\bBM25\b",
    ]
    candidate_files = [
        ROOT_DIR / "frontend" / "app" / "page.tsx",
        ROOT_DIR / "frontend" / "app" / "diem-chuan" / "page.tsx",
        ROOT_DIR / "frontend" / "app" / "tinh-diem" / "page.tsx",
        ROOT_DIR / "frontend" / "app" / "huong-dan" / "page.tsx",
        ROOT_DIR / "frontend" / "app" / "dang-nhap" / "page.tsx",
        ROOT_DIR / "frontend" / "app" / "thi-sinh" / "dang-ky" / "page.tsx",
        ROOT_DIR / "frontend" / "app" / "thi-sinh" / "ho-so" / "page.tsx",
        ROOT_DIR / "frontend" / "components" / "Header.tsx",
        ROOT_DIR / "frontend" / "components" / "CandidateChatWidget.tsx",
    ]
    for fpath in candidate_files:
        text = fpath.read_text(encoding="utf-8")
        for pat in banned_patterns:
            match = re.search(pat, text, flags=re.IGNORECASE if pat not in (r"\bAI\b", r"\bOCR\b", r"\bRAG\b") else 0)
            assert match is None, f"Banned term '{pat}' found in candidate UI file {fpath.name}: {match.group(0)}"
