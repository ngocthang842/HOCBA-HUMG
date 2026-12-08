from typing import Any, Optional

from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.operations import AuditLog


async def write_audit_log(
    db: AsyncSession,
    *,
    actor_id: Optional[int],
    actor_email: str,
    action: str,
    resource_type: str,
    resource_id: str = "",
    detail: Optional[dict[str, Any]] = None,
    request: Optional[Request] = None,
) -> None:
    ip = ""
    if request and request.client:
        ip = request.client.host
    entry = AuditLog(
        actor_id=actor_id,
        actor_email=actor_email or "",
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id),
        detail=detail,
        ip=ip,
    )
    db.add(entry)
    await db.flush()
