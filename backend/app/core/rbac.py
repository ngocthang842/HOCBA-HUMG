from dataclasses import dataclass
from types import SimpleNamespace
from typing import Callable, Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.cache import cache_service
from app.core.security import decode_token
from app.db.session import get_db
from app.models.auth import Role, RolePermission, User, UserRole, UserScope


bearer_scheme = HTTPBearer(auto_error=False)


ROLE_PERMISSIONS_MATRIX: dict[str, set[str]] = {
    "SUPER_ADMIN": {
        "view_transcript_image",
        "review_approve_update",
        "review_propose_reject",
        "review_reject",
        "manage_quotas_benchmarks",
        "publish_admission",
        "import_export_data",
        "manage_faq_propose",
        "manage_faq_approve",
        "manage_users",
        "manage_staff_l2_l3",
        "manage_system_config",
        "view_audit_logs",
        "manage_assignments",
        "send_notifications",
        "draft_notifications",
        "manage_tickets",
        "view_chat_logs",
        "view_analytics",
        "view_profiles",
        "manage_data_center",
        "backup_restore",
    },
    "ADMISSION_MANAGER": {
        "view_transcript_image",
        "review_approve_update",
        "review_propose_reject",
        "review_reject",
        "manage_quotas_benchmarks",
        "publish_admission",
        "import_export_data",
        "manage_faq_propose",
        "manage_faq_approve",
        "manage_staff_l2_l3",
        "view_audit_logs",
        "manage_assignments",
        "send_notifications",
        "draft_notifications",
        "manage_tickets",
        "view_chat_logs",
        "view_analytics",
        "view_profiles",
        "manage_data_center",
    },
    "REVIEWER": {
        "view_transcript_image",
        "review_approve_update",
        "review_propose_reject",
        "view_own_audit_logs",
        "view_analytics",
        "view_profiles",
    },
    "SUPPORT": {
        "view_masked_profiles",
        "view_profiles",
        "manage_tickets",
        "view_chat_logs",
        "manage_faq_propose",
        "draft_notifications",
        "view_own_audit_logs",
        "view_analytics",
    },
    "CANDIDATE": {
        "manage_own_profile",
    },
}


@dataclass
class CurrentUserContext:
    user: User
    roles: list[str]
    permissions: set[str]
    scopes: list[tuple[str, str]]  # [(scope_type, scope_value), ...]

    def has_role(self, *role_codes: str) -> bool:
        return any(r in self.roles for r in role_codes)

    def has_permission(self, perm: str) -> bool:
        return perm in self.permissions

    def is_staff(self) -> bool:
        return any(r != "CANDIDATE" for r in self.roles)


async def get_current_user_context(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> CurrentUserContext:
    if not credentials:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Chưa đăng nhập")
    try:
        payload = decode_token(credentials.credentials)
    except Exception:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Phiên đăng nhập hết hạn hoặc không hợp lệ")

    if payload.get("type") != "access":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token không hợp lệ")

    user_id = int(payload["sub"])
    cache_key = f"rbac:ctx:{user_id}"
    cached = await cache_service.get_json(cache_key)
    if cached is not None:
        if not cached.get("is_active") or cached.get("is_locked"):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Tài khoản bị khóa hoặc không tồn tại")
        user_proxy = SimpleNamespace(
            id=cached["id"],
            email=cached.get("email"),
            phone=cached.get("phone"),
            full_name=cached.get("full_name", ""),
            totp_enabled=bool(cached.get("totp_enabled", False)),
            is_active=True,
            is_locked=False,
        )
        return CurrentUserContext(
            user=user_proxy,
            roles=list(cached["roles"]),
            permissions=set(cached["permissions"]),
            scopes=[tuple(s) for s in cached["scopes"]],
        )

    stmt = (
        select(User)
        .options(
            selectinload(User.user_roles).selectinload(UserRole.role).selectinload(Role.role_permissions).selectinload(RolePermission.permission),
            selectinload(User.user_scopes),
        )
        .where(User.id == user_id)
    )
    res = await db.execute(stmt)
    user = res.scalar_one_or_none()
    if not user or not user.is_active or user.is_locked:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Tài khoản bị khóa hoặc không tồn tại")

    roles: list[str] = []
    permissions: set[str] = set()
    for ur in user.user_roles:
        role_code = ur.role.code
        roles.append(role_code)
        for rp in ur.role.role_permissions:
            permissions.add(rp.permission.code)
        # Merge fallback matrix to guarantee consistency
        permissions |= ROLE_PERMISSIONS_MATRIX.get(role_code, set())

    scopes = [(s.scope_type, s.scope_value) for s in user.user_scopes]
    if not scopes and ("SUPER_ADMIN" in roles or "ADMISSION_MANAGER" in roles or "AUDITOR" in roles):
        scopes = [("ALL", "*")]

    await cache_service.set_json(
        cache_key,
        {
            "id": user.id,
            "email": user.email,
            "phone": user.phone,
            "full_name": user.full_name,
            "totp_enabled": bool(user.totp_enabled),
            "is_active": bool(user.is_active),
            "is_locked": bool(user.is_locked),
            "roles": roles,
            "permissions": sorted(permissions),
            "scopes": [list(s) for s in scopes],
        },
        ttl_seconds=120,
    )

    return CurrentUserContext(user=user, roles=roles, permissions=permissions, scopes=scopes)


async def get_optional_user_context(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> Optional[CurrentUserContext]:
    if not credentials:
        return None
    try:
        return await get_current_user_context(credentials, db)
    except HTTPException:
        return None


def require(permission: str, *, allow_roles: Optional[list[str]] = None) -> Callable:
    async def _dep(ctx: CurrentUserContext = Depends(get_current_user_context)) -> CurrentUserContext:
        if allow_roles and ctx.has_role(*allow_roles):
            return ctx
        if not ctx.has_permission(permission):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Bạn không có quyền thực hiện thao tác này ({permission})",
            )
        return ctx

    return _dep


def require_staff() -> Callable:
    async def _dep(ctx: CurrentUserContext = Depends(get_current_user_context)) -> CurrentUserContext:
        if not ctx.is_staff():
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Chỉ tài khoản cán bộ mới được truy cập",
            )
        return ctx

    return _dep
