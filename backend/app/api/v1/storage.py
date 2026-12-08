import mimetypes
from fastapi import APIRouter, HTTPException, Query, Request, Response

from app.core.storage import storage_service, validate_image_bytes

router = APIRouter(prefix="/storage", tags=["Storage"])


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
        raise HTTPException(status_code=404, detail="Không tìm thấy tệp")

    ctype, _ = mimetypes.guess_type(object_key)
    return Response(content=data, media_type=ctype or "application/octet-stream")
