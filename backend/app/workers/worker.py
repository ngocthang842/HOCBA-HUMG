from datetime import datetime, timezone

from arq import cron
from arq.connections import RedisSettings
from sqlalchemy import delete

from app.core.config import settings
from app.db.session import AsyncSessionLocal
from app.models.admission import ReviewAssignment
from app.workers.ocr_runner import process_ocr_job


async def run_ocr_task(ctx, job_id: int) -> None:
    await process_ocr_job(job_id)


async def release_expired_claims(ctx=None) -> int:
    now = datetime.now(timezone.utc)
    async with AsyncSessionLocal() as db:
        res = await db.execute(
            delete(ReviewAssignment).where(ReviewAssignment.expires_at < now)
        )
        await db.commit()
        return res.rowcount or 0


class WorkerSettings:
    functions = [run_ocr_task]
    cron_jobs = [cron(release_expired_claims, minute={0, 5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55})]
    redis_settings = RedisSettings.from_dsn(settings.REDIS_URL or "redis://localhost:6379/0")
