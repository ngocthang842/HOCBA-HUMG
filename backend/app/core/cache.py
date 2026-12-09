import json
import time
from typing import Any, Optional

import redis.asyncio as aioredis

from app.core.config import settings


class CacheService:
    """Async cache using Redis when REDIS_URL is configured, with in-memory TTL fallback."""

    def __init__(self) -> None:
        self._memory: dict[str, tuple[float, str]] = {}
        self._redis: Optional[aioredis.Redis] = None
        if settings.REDIS_URL:
            self._redis = aioredis.from_url(settings.REDIS_URL, decode_responses=True)

    async def get_json(self, key: str) -> Optional[Any]:
        if self._redis:
            try:
                raw = await self._redis.get(key)
                return json.loads(raw) if raw else None
            except Exception:
                pass
        entry = self._memory.get(key)
        if not entry:
            return None
        expires_at, raw = entry
        if time.time() > expires_at:
            self._memory.pop(key, None)
            return None
        return json.loads(raw)

    async def set_json(self, key: str, value: Any, ttl_seconds: int = 600) -> None:
        raw = json.dumps(value, ensure_ascii=False, default=str)
        if self._redis:
            try:
                await self._redis.set(key, raw, ex=ttl_seconds)
                return
            except Exception:
                pass
        self._memory[key] = (time.time() + ttl_seconds, raw)

    async def delete_prefix(self, prefix: str) -> None:
        if self._redis:
            try:
                async for k in self._redis.scan_iter(f"{prefix}*"):
                    await self._redis.delete(k)
            except Exception:
                pass
        for k in list(self._memory.keys()):
            if k.startswith(prefix):
                self._memory.pop(k, None)


cache_service = CacheService()


async def get_cached_majors_info(db) -> dict[str, dict]:
    """Cache mapping major_code -> {name, benchmark_ref} for 5 minutes to avoid repeated catalog queries."""
    key = "catalog:majors_info"
    cached = await cache_service.get_json(key)
    if cached is not None:
        return cached
    from sqlalchemy import select
    from app.models.catalog import Major

    rows = (await db.execute(select(Major.code, Major.name, Major.benchmark_ref))).all()
    info = {code: {"name": name, "benchmark_ref": float(bench or 18.0)} for code, name, bench in rows}
    await cache_service.set_json(key, info, ttl_seconds=300)
    return info


async def get_cached_combos_map(db) -> dict[str, list[str]]:
    """Cache combination_code -> subject_codes for 5 minutes."""
    key = "catalog:combos_map"
    cached = await cache_service.get_json(key)
    if cached is not None:
        return cached
    from sqlalchemy import select
    from app.models.catalog import SubjectCombination

    rows = (await db.execute(select(SubjectCombination.code, SubjectCombination.subject_codes))).all()
    cmap = {code: list(scodes or []) for code, scodes in rows}
    await cache_service.set_json(key, cmap, ttl_seconds=300)
    return cmap
