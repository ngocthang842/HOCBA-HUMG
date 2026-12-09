import hashlib
import random
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, EmailStr
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.audit import write_audit_log
from app.core.config import settings
from app.core.rbac import CurrentUserContext, get_current_user_context
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    decrypt_pii,
    encrypt_pii,
    generate_totp_secret,
    get_totp_uri,
    hash_lookup,
    hash_password,
    rate_limiter,
    verify_password,
    verify_totp,
)
from app.core.vn_text import remove_accents
from app.db.session import get_db
from app.models.auth import OtpCode, RefreshToken, Role, User, UserRole

router = APIRouter(prefix="/auth", tags=["Auth"])


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str
    full_name: str
    phone: Optional[str] = None


class LoginRequest(BaseModel):
    email: EmailStr
    password: str
    totp_code: Optional[str] = None


class OtpRequest(BaseModel):
    target: str  # phone or email
    purpose: str = "login"  # login | reset_password


class OtpVerifyRequest(BaseModel):
    target: str
    code: str
    full_name: Optional[str] = None


class ResetPasswordConfirm(BaseModel):
    target: str
    code: str
    new_password: str


class GoogleLoginRequest(BaseModel):
    email: EmailStr
    full_name: str
    google_sub: str


class TotpVerifyPayload(BaseModel):
    code: str


async def _issue_tokens(db: AsyncSession, user: User, response: Response) -> dict:
    roles = [ur.role.code for ur in user.user_roles]
    access = create_access_token(str(user.id), roles, {"email": user.email})
    refresh = create_refresh_token(str(user.id))
    db.add(
        RefreshToken(
            user_id=user.id,
            token_hash=hashlib.sha256(refresh.encode()).hexdigest(),
            expires_at=datetime.now(timezone.utc) + timedelta(days=settings.JWT_REFRESH_EXPIRE_DAYS),
        )
    )
    user.last_login_at = datetime.now(timezone.utc)
    await db.flush()
    response.set_cookie(
        key="mda_refresh_token",
        value=refresh,
        httponly=True,
        samesite="lax",
        max_age=settings.JWT_REFRESH_EXPIRE_DAYS * 86400,
    )
    return {
        "access_token": access,
        "refresh_token": refresh,
        "token_type": "bearer",
        "user": {
            "id": user.id,
            "email": user.email,
            "full_name": user.full_name,
            "roles": roles,
            "totp_enabled": user.totp_enabled,
        },
    }


async def _load_user_by_id(db: AsyncSession, user_id: int) -> Optional[User]:
    res = await db.execute(
        select(User).options(selectinload(User.user_roles).selectinload(UserRole.role)).where(User.id == user_id)
    )
    return res.scalar_one_or_none()


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(payload: RegisterRequest, request: Request, response: Response, db: AsyncSession = Depends(get_db)):
    if len(payload.password) < 6:
        raise HTTPException(status_code=400, detail="Mật khẩu tối thiểu 6 ký tự")
    exists = (await db.execute(select(User).where(User.email == payload.email.lower()))).scalar_one_or_none()
    if exists:
        raise HTTPException(status_code=400, detail="Email đã được đăng ký")

    cand_role = (await db.execute(select(Role).where(Role.code == "CANDIDATE"))).scalar_one()
    user = User(
        email=payload.email.lower(),
        phone=encrypt_pii(payload.phone) if payload.phone else None,
        phone_hash=hash_lookup(payload.phone) if payload.phone else None,
        full_name=payload.full_name.strip(),
        full_name_unaccent=remove_accents(payload.full_name),
        password_hash=hash_password(payload.password),
        is_active=True,
    )
    db.add(user)
    await db.flush()
    db.add(UserRole(user_id=user.id, role_id=cand_role.id))
    await db.flush()

    loaded = await _load_user_by_id(db, user.id)
    tokens = await _issue_tokens(db, loaded, response)  # type: ignore
    await write_audit_log(db, actor_id=user.id, actor_email=user.email or "", action="REGISTER", resource_type="user", resource_id=str(user.id), request=request)
    await db.commit()
    return tokens


@router.post("/login")
async def login(payload: LoginRequest, request: Request, response: Response, db: AsyncSession = Depends(get_db)):
    res = await db.execute(
        select(User).options(selectinload(User.user_roles).selectinload(UserRole.role)).where(User.email == payload.email.lower())
    )
    user = res.scalar_one_or_none()
    if not user or not verify_password(payload.password, user.password_hash or ""):
        raise HTTPException(status_code=401, detail="Email hoặc mật khẩu không chính xác")
    if not user.is_active or user.is_locked:
        raise HTTPException(status_code=403, detail="Tài khoản đã bị khóa")

    roles = [ur.role.code for ur in user.user_roles]
    if user.totp_enabled and any(r in ("SUPER_ADMIN", "ADMISSION_MANAGER") for r in roles):
        if not payload.totp_code:
            raise HTTPException(status_code=400, detail="Tài khoản yêu cầu mã xác thực 2 bước (2FA)")
        if not verify_totp(user.totp_secret or "", payload.totp_code):
            raise HTTPException(status_code=401, detail="Mã 2FA không đúng")

    tokens = await _issue_tokens(db, user, response)
    await write_audit_log(db, actor_id=user.id, actor_email=user.email or "", action="LOGIN", resource_type="user", resource_id=str(user.id), request=request)
    await db.commit()
    return tokens


@router.post("/otp/request")
async def request_otp(payload: OtpRequest, db: AsyncSession = Depends(get_db)):
    target = payload.target.strip().lower()
    if not rate_limiter.check(f"otp:{target}", limit=5, window_seconds=3600):
        raise HTTPException(status_code=429, detail="Bạn đã yêu cầu OTP quá 5 lần trong 1 giờ. Vui lòng thử lại sau.")

    code = f"{random.randint(100000, 999999)}"
    db.add(
        OtpCode(
            target=target,
            purpose=payload.purpose,
            code=code,
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=10),
        )
    )
    await db.commit()
    # Dev/Mock OTP logging
    print(f"[OTP {settings.OTP_PROVIDER}] target={target} purpose={payload.purpose} code={code}")
    resp = {"message": "Mã OTP đã được gửi", "expires_in": 600}
    if settings.APP_ENV in ("development", "test"):
        resp["dev_otp"] = code
    return resp


@router.post("/otp/verify")
async def verify_otp(payload: OtpVerifyRequest, request: Request, response: Response, db: AsyncSession = Depends(get_db)):
    target = payload.target.strip().lower()
    now = datetime.now(timezone.utc)
    res = await db.execute(
        select(OtpCode)
        .where(OtpCode.target == target, OtpCode.purpose == "login", OtpCode.used == False)  # noqa: E712
        .order_by(OtpCode.id.desc())
    )
    otp = res.scalars().first()
    if not otp or otp.code != payload.code.strip():
        raise HTTPException(status_code=400, detail="Mã OTP không đúng")
    exp = otp.expires_at if otp.expires_at.tzinfo else otp.expires_at.replace(tzinfo=timezone.utc)
    if exp < now:
        raise HTTPException(status_code=400, detail="Mã OTP đã hết hạn")

    otp.used = True
    phone_hash = hash_lookup(target)
    user_res = await db.execute(
        select(User)
        .options(selectinload(User.user_roles).selectinload(UserRole.role))
        .where((User.phone_hash == phone_hash) | (User.email == target))
    )
    user = user_res.scalar_one_or_none()
    if not user:
        cand_role = (await db.execute(select(Role).where(Role.code == "CANDIDATE"))).scalar_one()
        is_email = "@" in target
        fname = (payload.full_name or "Thí sinh mới").strip()
        user = User(
            email=target if is_email else None,
            phone=None if is_email else encrypt_pii(target),
            phone_hash=None if is_email else phone_hash,
            full_name=fname,
            full_name_unaccent=remove_accents(fname),
            is_active=True,
        )
        db.add(user)
        await db.flush()
        db.add(UserRole(user_id=user.id, role_id=cand_role.id))
        await db.flush()
        user = await _load_user_by_id(db, user.id)

    if not user or not user.is_active or user.is_locked:
        raise HTTPException(status_code=403, detail="Tài khoản bị khóa")

    tokens = await _issue_tokens(db, user, response)
    await write_audit_log(db, actor_id=user.id, actor_email=user.email or target, action="LOGIN_OTP", resource_type="user", resource_id=str(user.id), request=request)
    await db.commit()
    return tokens


@router.post("/password/reset-confirm")
async def reset_password_confirm(payload: ResetPasswordConfirm, db: AsyncSession = Depends(get_db)):
    if len(payload.new_password) < 6:
        raise HTTPException(status_code=400, detail="Mật khẩu mới tối thiểu 6 ký tự")
    target = payload.target.strip().lower()
    res = await db.execute(
        select(OtpCode)
        .where(OtpCode.target == target, OtpCode.purpose == "reset_password", OtpCode.used == False)  # noqa: E712
        .order_by(OtpCode.id.desc())
    )
    otp = res.scalars().first()
    if not otp or otp.code != payload.code.strip():
        raise HTTPException(status_code=400, detail="Mã OTP không đúng hoặc đã hết hạn")
    otp.used = True

    phone_hash = hash_lookup(target)
    user = (
        await db.execute(select(User).where((User.email == target) | (User.phone_hash == phone_hash)))
    ).scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="Không tìm thấy tài khoản")
    user.password_hash = hash_password(payload.new_password)
    await db.commit()
    return {"message": "Đặt lại mật khẩu thành công"}


@router.post("/google")
async def google_login(payload: GoogleLoginRequest, request: Request, response: Response, db: AsyncSession = Depends(get_db)):
    email = payload.email.lower()
    res = await db.execute(
        select(User).options(selectinload(User.user_roles).selectinload(UserRole.role)).where(User.email == email)
    )
    user = res.scalar_one_or_none()
    if not user:
        cand_role = (await db.execute(select(Role).where(Role.code == "CANDIDATE"))).scalar_one()
        user = User(
            email=email,
            google_sub=payload.google_sub,
            full_name=payload.full_name.strip(),
            full_name_unaccent=remove_accents(payload.full_name),
            is_active=True,
        )
        db.add(user)
        await db.flush()
        db.add(UserRole(user_id=user.id, role_id=cand_role.id))
        await db.flush()
        user = await _load_user_by_id(db, user.id)
    if not user or user.is_locked:
        raise HTTPException(status_code=403, detail="Tài khoản bị khóa")

    tokens = await _issue_tokens(db, user, response)
    await write_audit_log(db, actor_id=user.id, actor_email=email, action="LOGIN_GOOGLE", resource_type="user", resource_id=str(user.id), request=request)
    await db.commit()
    return tokens


@router.post("/refresh")
async def refresh_token(request: Request, response: Response, db: AsyncSession = Depends(get_db)):
    raw = request.cookies.get("mda_refresh_token")
    if not raw:
        body = await request.json() if request.headers.get("content-type", "").startswith("application/json") else {}
        raw = body.get("refresh_token")
    if not raw:
        raise HTTPException(status_code=401, detail="Thiếu refresh token")

    try:
        payload = decode_token(raw)
    except Exception:
        raise HTTPException(status_code=401, detail="Refresh token không hợp lệ")

    thash = hashlib.sha256(raw.encode()).hexdigest()
    rt_row = (await db.execute(select(RefreshToken).where(RefreshToken.token_hash == thash, RefreshToken.revoked == False))).scalar_one_or_none()  # noqa: E712
    if not rt_row:
        raise HTTPException(status_code=401, detail="Refresh token đã bị thu hồi")

    rt_row.revoked = True
    user = await _load_user_by_id(db, int(payload["sub"]))
    if not user or user.is_locked:
        raise HTTPException(status_code=403, detail="Tài khoản không khả dụng")
    tokens = await _issue_tokens(db, user, response)
    await db.commit()
    return tokens


@router.post("/logout")
async def logout(request: Request, response: Response, db: AsyncSession = Depends(get_db)):
    raw = request.cookies.get("mda_refresh_token")
    if raw:
        thash = hashlib.sha256(raw.encode()).hexdigest()
        rt = (await db.execute(select(RefreshToken).where(RefreshToken.token_hash == thash))).scalar_one_or_none()
        if rt:
            rt.revoked = True
            await db.commit()
    response.delete_cookie("mda_refresh_token")
    return {"message": "Đã đăng xuất"}


@router.get("/me")
async def get_me(ctx: CurrentUserContext = Depends(get_current_user_context)):
    return {
        "id": ctx.user.id,
        "email": ctx.user.email,
        "phone": decrypt_pii(ctx.user.phone),
        "full_name": ctx.user.full_name,
        "roles": ctx.roles,
        "permissions": sorted(ctx.permissions),
        "scopes": [{"type": t, "value": v} for t, v in ctx.scopes],
        "totp_enabled": ctx.user.totp_enabled,
    }


@router.post("/2fa/setup")
async def setup_2fa(ctx: CurrentUserContext = Depends(get_current_user_context), db: AsyncSession = Depends(get_db)):
    from app.core.cache import cache_service

    u = await db.get(User, ctx.user.id)
    if not u:
        raise HTTPException(status_code=404, detail="Không tìm thấy người dùng")
    secret = generate_totp_secret()
    u.totp_secret = secret
    await db.commit()
    await cache_service.delete_prefix(f"rbac:ctx:{ctx.user.id}")
    return {
        "secret": secret,
        "otpauth_uri": get_totp_uri(secret, u.email or f"user_{u.id}@mda.edu.vn"),
    }


@router.post("/2fa/enable")
async def enable_2fa(payload: TotpVerifyPayload, ctx: CurrentUserContext = Depends(get_current_user_context), db: AsyncSession = Depends(get_db)):
    from app.core.cache import cache_service

    u = await db.get(User, ctx.user.id)
    if not u or not u.totp_secret or not verify_totp(u.totp_secret, payload.code):
        raise HTTPException(status_code=400, detail="Mã OTP 2FA không đúng")
    u.totp_enabled = True
    await db.commit()
    await cache_service.delete_prefix(f"rbac:ctx:{ctx.user.id}")
    return {"message": "Đã bật xác thực 2 bước (2FA)"}
