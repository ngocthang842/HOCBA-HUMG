import asyncio
import mimetypes
from fastapi import APIRouter, HTTPException, Query, Request, Response
from sqlalchemy import select

from app.core.config import settings
from app.core.storage import storage_service, validate_image_bytes
from app.db.session import AsyncSessionLocal
from app.models.operations import StoredFileBlob

router = APIRouter(prefix="/storage", tags=["Storage"])


async def _persist_blob_to_db(object_key: str, data: bytes, content_type: str) -> None:
    """Sao lưu bất đồng bộ ảnh người dùng tải lên vào Database để không mất khi container Cloud khởi động lại."""
    try:
        async with AsyncSessionLocal() as db:
            row = await db.get(StoredFileBlob, object_key)
            if row:
                row.data = data
                row.content_type = content_type
            else:
                db.add(StoredFileBlob(object_key=object_key, content_type=content_type, data=data))
            await db.commit()
    except Exception:
        pass


@router.put("/upload/{object_key:path}")
async def upload_local_signed(
    object_key: str,
    request: Request,
    expires: int = Query(...),
    sig: str = Query(...),
):
    if not storage_service.verify_local_signature(object_key, "PUT", expires, sig):
        raise HTTPException(status_code=403, detail="Liên kết tải lên hết hạn hoặc không hợp lệ")

    body = await request.body()
    # Validate magic bytes for images; allow PDF for priority proofs
    if object_key.lower().endswith(".pdf") or body[:4] == b"%PDF":
        if len(body) > 10 * 1024 * 1024:
            raise HTTPException(status_code=400, detail="Dung lượng tệp vượt quá 10MB")
        content_type = "application/pdf"
    else:
        try:
            content_type = validate_image_bytes(body)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    storage_service.put_bytes(object_key, body, content_type=content_type)
    if settings.is_postgres and not object_key.startswith("real25/"):
        asyncio.create_task(_persist_blob_to_db(object_key, body, content_type))
    return {"object_key": object_key, "size": len(body), "content_type": content_type}


@router.get("/file/{object_key:path}")
async def get_local_signed(
    object_key: str,
    expires: int = Query(...),
    sig: str = Query(...),
):
    if not storage_service.verify_local_signature(object_key, "GET", expires, sig):
        raise HTTPException(status_code=403, detail="Liên kết xem tệp đã hết hạn")
    try:
        data = storage_service.get_bytes(object_key)
    except FileNotFoundError:
        # Khôi phục tự động từ PostgreSQL nếu container Hugging Face vừa khởi động lại
        async with AsyncSessionLocal() as db:
            row = (
                await db.execute(select(StoredFileBlob).where(StoredFileBlob.object_key == object_key))
            ).scalar_one_or_none()
        if not row:
            raise HTTPException(status_code=404, detail="Không tìm thấy tệp")
        data = row.data
        storage_service.put_bytes(object_key, data, content_type=row.content_type)

    ctype, _ = mimetypes.guess_type(object_key)
    return Response(
        content=data,
        media_type=ctype or "application/octet-stream",
        headers={"Cache-Control": "private, max-age=300"},
    )
