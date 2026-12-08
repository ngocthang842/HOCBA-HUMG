import hashlib
import hmac
import os
import time
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse

import boto3
from botocore.client import Config

from app.core.config import settings


ALLOWED_IMAGE_MAGIC = {
    b"\xff\xd8\xff": "image/jpeg",
    b"\x89PNG\r\n\x1a\n": "image/png",
    b"RIFF": "image/webp",  # also verify WEBP at offset 8
}


def validate_image_bytes(data: bytes, max_bytes: int = 10 * 1024 * 1024) -> str:
    if not data:
        raise ValueError("Tệp trống")
    if len(data) > max_bytes:
        raise ValueError("Dung lượng tệp vượt quá 10MB")
    if data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if data[:4] == b"RIFF" and len(data) >= 12 and data[8:12] == b"WEBP":
        return "image/webp"
    raise ValueError("Chỉ hỗ trợ định dạng ảnh JPG, PNG hoặc WebP")


class StorageService:
    def __init__(self) -> None:
        self.backend = settings.STORAGE_BACKEND
        self.local_dir = Path(settings.LOCAL_STORAGE_DIR)
        if self.backend == "local":
            self.local_dir.mkdir(parents=True, exist_ok=True)
        else:
            self._s3_internal = boto3.client(
                "s3",
                endpoint_url=settings.MINIO_ENDPOINT,
                aws_access_key_id=settings.MINIO_ACCESS_KEY,
                aws_secret_access_key=settings.MINIO_SECRET_KEY,
                config=Config(signature_version="s3v4"),
                region_name="us-east-1",
            )
            self._s3_public = boto3.client(
                "s3",
                endpoint_url=settings.MINIO_PUBLIC_ENDPOINT,
                aws_access_key_id=settings.MINIO_ACCESS_KEY,
                aws_secret_access_key=settings.MINIO_SECRET_KEY,
                config=Config(signature_version="s3v4"),
                region_name="us-east-1",
            )

    def _sign_local(self, object_key: str, method: str, expires_at: int) -> str:
        msg = f"{method}:{object_key}:{expires_at}".encode("utf-8")
        return hmac.new(settings.SECRET_KEY.encode("utf-8"), msg, hashlib.sha256).hexdigest()

    def verify_local_signature(self, object_key: str, method: str, expires: int, sig: str) -> bool:
        if int(time.time()) > expires:
            return False
        expected = self._sign_local(object_key, method, expires)
        return hmac.compare_digest(expected, sig)

    def presign_upload(self, object_key: str, content_type: str = "image/jpeg", expires_sec: int = 300) -> dict:
        if self.backend == "local":
            expires = int(time.time()) + expires_sec
            sig = self._sign_local(object_key, "PUT", expires)
            return {
                "upload_url": f"/api/v1/storage/upload/{object_key}?expires={expires}&sig={sig}",
                "object_key": object_key,
                "expires_in": expires_sec,
            }
        url = self._s3_public.generate_presigned_url(
            "put_object",
            Params={
                "Bucket": settings.MINIO_BUCKET,
                "Key": object_key,
                "ContentType": content_type,
            },
            ExpiresIn=expires_sec,
        )
        return {"upload_url": url, "object_key": object_key, "expires_in": expires_sec}

    def presign_download(self, object_key: str, expires_sec: int = 300) -> str:
        if self.backend == "local":
            expires = int(time.time()) + expires_sec
            sig = self._sign_local(object_key, "GET", expires)
            return f"/api/v1/storage/file/{object_key}?expires={expires}&sig={sig}"
        return self._s3_public.generate_presigned_url(
            "get_object",
            Params={"Bucket": settings.MINIO_BUCKET, "Key": object_key},
            ExpiresIn=expires_sec,
        )

    def put_bytes(self, object_key: str, data: bytes, content_type: str = "application/octet-stream") -> None:
        if self.backend == "local":
            target = (self.local_dir / object_key).resolve()
            if not str(target).startswith(str(self.local_dir.resolve())):
                raise ValueError("Invalid object key")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            return
        self._s3_internal.put_object(
            Bucket=settings.MINIO_BUCKET,
            Key=object_key,
            Body=data,
            ContentType=content_type,
        )

    def get_bytes(self, object_key: str) -> bytes:
        if self.backend == "local":
            target = (self.local_dir / object_key).resolve()
            if not str(target).startswith(str(self.local_dir.resolve())) or not target.exists():
                raise FileNotFoundError(object_key)
            return target.read_bytes()
        resp = self._s3_internal.get_object(Bucket=settings.MINIO_BUCKET, Key=object_key)
        return resp["Body"].read()

    def exists(self, object_key: str) -> bool:
        if self.backend == "local":
            target = (self.local_dir / object_key).resolve()
            return str(target).startswith(str(self.local_dir.resolve())) and target.exists()
        try:
            self._s3_internal.head_object(Bucket=settings.MINIO_BUCKET, Key=object_key)
            return True
        except Exception:
            return False

    def delete(self, object_key: str) -> None:
        if self.backend == "local":
            target = (self.local_dir / object_key).resolve()
            if str(target).startswith(str(self.local_dir.resolve())) and target.exists():
                target.unlink()
            return
        self._s3_internal.delete_object(Bucket=settings.MINIO_BUCKET, Key=object_key)

    def list_objects(self) -> list[dict]:
        if self.backend == "local":
            items = []
            base = self.local_dir.resolve()
            for root, _, files in os.walk(base):
                for f in files:
                    p = Path(root) / f
                    rel = p.relative_to(base).as_posix()
                    items.append({"key": rel, "size": p.stat().st_size})
            return items
        resp = self._s3_internal.list_objects_v2(Bucket=settings.MINIO_BUCKET)
        return [{"key": o["Key"], "size": o["Size"]} for o in resp.get("Contents", [])]


storage_service = StorageService()
