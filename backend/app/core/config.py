from pathlib import Path
from typing import List
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_DIR = Path(__file__).resolve().parents[3]


def to_asyncpg_url(raw_url: str) -> tuple[str, bool]:
    """Convert postgres:// or postgresql:// URL (with optional sslmode) into asyncpg-compatible URL + ssl flag."""
    url = (raw_url or "").strip()
    if not url or url.startswith("sqlite"):
        return url, False
    url = "".join(url.split())
    if url.startswith("postgres://"):
        url = "postgresql+asyncpg://" + url[len("postgres://") :]
    elif url.startswith("postgresql://"):
        url = "postgresql+asyncpg://" + url[len("postgresql://") :]

    # Tự động mã hóa ký tự đặc biệt (@, #, /) và gỡ dấu ngoặc vuông [mật_khẩu] nếu người dùng quên xóa ngoặc mẫu Supabase
    if "://" in url and "@" in url.split("://", 1)[1]:
        scheme, rest = url.split("://", 1)
        userinfo, hostpart = rest.rsplit("@", 1)
        if ":" in userinfo:
            uname, upass = userinfo.split(":", 1)
            from urllib.parse import quote, unquote

            raw_pass = unquote(upass)
            if (
                raw_pass.startswith("[")
                and raw_pass.endswith("]")
                and raw_pass.upper() != "[YOUR-DATABASE-PASSWORD]"
                and len(raw_pass) > 2
            ):
                raw_pass = raw_pass[1:-1]
            upass_enc = quote(raw_pass, safe="")
            url = f"{scheme}://{uname}:{upass_enc}@{hostpart}"

    parsed = urlparse(url)
    q = dict(parse_qsl(parsed.query))
    sslmode = q.pop("sslmode", "")
    q.pop("channel_binding", None)
    q.pop("pgbouncer", None)
    q.pop("options", None)
    need_ssl = sslmode in ("require", "verify-ca", "verify-full", "prefer") or "neon.tech" in (parsed.hostname or "") or "supabase" in (parsed.hostname or "")
    clean_url = urlunparse(parsed._replace(query=urlencode(q)))
    return clean_url, need_ssl


def to_sync_pg_url(raw_url: str) -> str:
    """Convert any postgres/asyncpg URL into psycopg2 sync URL for Alembic."""
    url = (raw_url or "").strip()
    if url.startswith("postgresql+asyncpg://"):
        url = "postgresql+psycopg2://" + url[len("postgresql+asyncpg://") :]
    elif url.startswith("postgres://"):
        url = "postgresql+psycopg2://" + url[len("postgres://") :]
    elif url.startswith("postgresql://"):
        url = "postgresql+psycopg2://" + url[len("postgresql://") :]
    parsed = urlparse(url)
    q = dict(parse_qsl(parsed.query))
    q.pop("pgbouncer", None)
    return urlunparse(parsed._replace(query=urlencode(q)))


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_ENV: str = "development"
    APP_NAME: str = "Cổng xét tuyển học bạ MDA"
    SECRET_KEY: str = "mda-dev-super-secret-change-in-production-32chars"
    JWT_ACCESS_EXPIRE_MINUTES: int = 15
    JWT_REFRESH_EXPIRE_DAYS: int = 7
    PII_ENCRYPTION_KEY: str = "mda-pii-32-byte-encryption-key!!"

    DATABASE_URL: str = "postgresql+asyncpg://mda_user:mda_pass@localhost:5432/mda_admission"
    DATABASE_URL_SYNC: str = ""

    REDIS_URL: str = ""

    STORAGE_BACKEND: str = "local"  # local | minio
    LOCAL_STORAGE_DIR: str = str(ROOT_DIR / "backend" / "storage_data")
    MINIO_ENDPOINT: str = "http://minio:9000"
    MINIO_PUBLIC_ENDPOINT: str = "http://localhost/storage"
    MINIO_ACCESS_KEY: str = "minioadmin"
    MINIO_SECRET_KEY: str = "minioadmin123"
    MINIO_BUCKET: str = "hocba"

    OCR_PROVIDER: str = "mock"
    OCR_MODEL_VERSION: str = "mock-v1.0"
    MOCK_ERROR_RATE: float = 0.08
    OCR_DET_MODEL_DIR: str = "/models/picodet"
    OCR_REC_MODEL_DIR: str = "/models/paddle_rec"
    OCR_DEVICE: str = "cpu"

    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""
    GOOGLE_REDIRECT_URI: str = "http://localhost:3000/api/auth/google/callback"
    OTP_PROVIDER: str = "mock"
    TURNSTILE_SITE_KEY: str = "1x00000000000000000000AA"
    TURNSTILE_SECRET_KEY: str = "1x0000000000000000000000000000000AA"
    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000,http://localhost"

    SMTP_HOST: str = "mailpit"
    SMTP_PORT: int = 1025
    SMTP_FROM: str = "tuyensinh@humg.edu.vn"

    GEMINI_API_KEY: str = ""
    AI_ADVANCED_ENABLED: bool = False

    SEED_DEFAULT_PASSWORD: str = "Mda@2026!"

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def async_database_url_and_ssl(self) -> tuple[str, bool]:
        return to_asyncpg_url(self.DATABASE_URL)

    @property
    def sync_database_url(self) -> str:
        if self.DATABASE_URL_SYNC:
            return to_sync_pg_url(self.DATABASE_URL_SYNC)
        return to_sync_pg_url(self.DATABASE_URL)

    @property
    def is_postgres(self) -> bool:
        u = self.DATABASE_URL.strip().lower()
        return u.startswith("postgres")


settings = Settings()
