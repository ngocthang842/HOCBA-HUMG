from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, EmailStr
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.audit import write_audit_log
from app.core.config import settings
from app.core.rbac import CurrentUserContext, require, require_staff
from app.core.security import hash_password
from app.core.vn_text import remove_accents
from app.db.session import get_db
from app.models.admission import AdmissionProfile
from app.models.auth import Role, User, UserRole, UserScope
from app.models.operations import (
    AuditLog,
    ChatLog,
    IntentModel,
    KnowledgeDoc,
    Notification,
    NotificationTemplate,
    SupportTicket,
    SystemSetting,
    TicketMessage,
)
from app.chat.handlers import ensure_retriever_loaded
from app.chat.intent_classifier import intent_classifier
from app.services.notification_service import send_notification

router = APIRouter(prefix="/staff", tags=["Staff Admin & Ops"])


# === 7. Thong bao ===
class TemplateUpsert(BaseModel):
    code: str
    name: str
    channel: str = "EMAIL"
    subject: str
    body: str


class BatchNotifyRequest(BaseModel):
    template_code: str
    status_filter: str = "NEED_UPDATE"
    custom_reason: str = ""
    channel: str = "EMAIL"


@router.get("/notifications")
async def get_notifications_center(ctx: CurrentUserContext = Depends(require("draft_notifications")), db: AsyncSession = Depends(get_db)):
    templates = (await db.execute(select(NotificationTemplate).order_by(NotificationTemplate.id))).scalars().all()
    logs = (await db.execute(select(Notification).order_by(Notification.id.desc()).limit(100))).scalars().all()
    return {
        "templates": [
            {"id": t.id, "code": t.code, "name": t.name, "channel": t.channel, "subject": t.subject, "body": t.body}
            for t in templates
        ],
        "logs": [
            {
                "id": l.id,
                "channel": l.channel,
                "recipient": l.recipient,
                "template_code": l.template_code,
                "subject": l.subject,
                "status": l.status,
                "sent_at": l.sent_at.isoformat() if l.sent_at else None,
            }
            for l in logs
        ],
    }


@router.post("/notifications/templates")
async def upsert_template(payload: TemplateUpsert, ctx: CurrentUserContext = Depends(require("draft_notifications")), db: AsyncSession = Depends(get_db)):
    tpl = (await db.execute(select(NotificationTemplate).where(NotificationTemplate.code == payload.code))).scalar_one_or_none()
    if not tpl:
        tpl = NotificationTemplate(code=payload.code, name=payload.name, channel=payload.channel, subject=payload.subject, body=payload.body)
        db.add(tpl)
    else:
        tpl.name = payload.name
        tpl.channel = payload.channel
        tpl.subject = payload.subject
        tpl.body = payload.body
    await db.commit()
    return {"message": "Đã lưu mẫu thông báo"}


@router.post("/notifications/send-batch")
async def send_batch_notifications(payload: BatchNotifyRequest, ctx: CurrentUserContext = Depends(require("send_notifications")), db: AsyncSession = Depends(get_db)):
    stmt = select(AdmissionProfile)
    if payload.status_filter:
        stmt = stmt.where(AdmissionProfile.status == payload.status_filter)
    profs = (await db.execute(stmt)).scalars().all()
    sent = 0
    for p in profs:
        if not p.email:
            continue
        await send_notification(
            db,
            user_id=p.user_id,
            profile_id=p.id,
            channel=payload.channel,
            recipient=p.email,
            template_code=payload.template_code,
            variables={
                "ho_ten": p.full_name,
                "ma_ho_so": p.profile_code or str(p.id),
                "ly_do": payload.custom_reason or p.reviewer_note or "",
            },
        )
        sent += 1
    await db.commit()
    return {"sent_count": sent}


# === 8. Ho tro & Kho tri thuc ===
class TicketReplyRequest(BaseModel):
    content: str
    status: str = "RESOLVED"


class KnowledgeDocUpsert(BaseModel):
    id: Optional[int] = None
    intent: str
    role_scope: str = "all"
    title: str
    questions: list[str]
    answer: str
    needs_confirmation: bool = False
    is_approved: bool = True


class ChatReviewSuggest(BaseModel):
    suggested_intent: str
    suggested_answer: str
    approve: bool = False


@router.get("/support")
async def get_support_and_kb(ctx: CurrentUserContext = Depends(require_staff()), db: AsyncSession = Depends(get_db)):
    tickets = (await db.execute(select(SupportTicket).order_by(SupportTicket.id.desc()).limit(100))).scalars().all()
    ticket_items = []
    for t in tickets:
        msgs = (await db.execute(select(TicketMessage).where(TicketMessage.ticket_id == t.id).order_by(TicketMessage.id))).scalars().all()
        ticket_items.append(
            {
                "id": t.id,
                "subject": t.subject,
                "status": t.status,
                "created_at": t.created_at.isoformat(),
                "messages": [{"id": m.id, "sender_role": m.sender_role, "content": m.content, "created_at": m.created_at.isoformat()} for m in msgs],
            }
        )

    low_chats = (
        await db.execute(
            select(ChatLog)
            .where((ChatLog.needs_review == True) | (ChatLog.feedback == "down"))  # noqa: E712
            .order_by(ChatLog.id.desc())
            .limit(100)
        )
    ).scalars().all()

    docs = (await db.execute(select(KnowledgeDoc).order_by(KnowledgeDoc.id.desc()))).scalars().all()
    models = (await db.execute(select(IntentModel).order_by(IntentModel.id.desc()).limit(10))).scalars().all()

    return {
        "tickets": ticket_items,
        "chat_reviews": [
            {
                "id": c.id,
                "question": c.question,
                "predicted_intent": c.predicted_intent,
                "confidence": c.confidence,
                "answer": c.answer,
                "feedback": c.feedback,
                "suggested_intent": c.suggested_intent,
                "suggested_answer": c.suggested_answer,
                "approved_for_train": c.approved_for_train,
            }
            for c in low_chats
        ],
        "knowledge_docs": [
            {
                "id": d.id,
                "intent": d.intent,
                "role_scope": d.role_scope,
                "title": d.title,
                "questions": d.questions,
                "answer": d.answer,
                "needs_confirmation": d.needs_confirmation,
                "is_approved": d.is_approved,
            }
            for d in docs
        ],
        "intent_models": [
            {
                "id": m.id,
                "version": m.version,
                "macro_f1": m.macro_f1,
                "sample_count": m.sample_count,
                "is_active": m.is_active,
                "trained_at": m.trained_at.isoformat(),
            }
            for m in models
        ],
    }


@router.post("/support/tickets/{ticket_id}/reply")
async def reply_ticket(ticket_id: int, payload: TicketReplyRequest, ctx: CurrentUserContext = Depends(require("manage_tickets")), db: AsyncSession = Depends(get_db)):
    t = (await db.execute(select(SupportTicket).where(SupportTicket.id == ticket_id))).scalar_one_or_none()
    if not t:
        raise HTTPException(status_code=404, detail="Không tìm thấy phiếu hỗ trợ")
    t.status = payload.status
    t.assigned_to = ctx.user.id
    db.add(TicketMessage(ticket_id=t.id, sender_id=ctx.user.id, sender_role="STAFF", content=payload.content.strip()))
    await db.commit()
    return {"message": "Đã trả lời phiếu hỗ trợ"}


@router.post("/support/chat-reviews/{chat_id}")
async def review_chat_log(chat_id: int, payload: ChatReviewSuggest, ctx: CurrentUserContext = Depends(require("manage_faq_propose")), db: AsyncSession = Depends(get_db)):
    c = (await db.execute(select(ChatLog).where(ChatLog.id == chat_id))).scalar_one_or_none()
    if not c:
        raise HTTPException(status_code=404, detail="Không tìm thấy log chat")
    c.suggested_intent = payload.suggested_intent
    c.suggested_answer = payload.suggested_answer
    if payload.approve:
        if not ctx.has_permission("manage_faq_approve"):
            raise HTTPException(status_code=403, detail="Chỉ Trưởng ban tuyển sinh mới có quyền duyệt vào kho tri thức")
        c.approved_for_train = True
        c.needs_review = False
        db.add(
            KnowledgeDoc(
                intent=payload.suggested_intent,
                role_scope="candidate",
                title=c.question[:120],
                questions=[c.question],
                answer=payload.suggested_answer,
                is_approved=True,
            )
        )
    await db.commit()
    await ensure_retriever_loaded(db, force=True)
    return {"message": "Đã cập nhật đề xuất huấn luyện"}


@router.post("/knowledge-docs")
async def upsert_knowledge_doc(payload: KnowledgeDocUpsert, ctx: CurrentUserContext = Depends(require("manage_faq_propose")), db: AsyncSession = Depends(get_db)):
    can_approve = ctx.has_permission("manage_faq_approve")
    if payload.id:
        doc = (await db.execute(select(KnowledgeDoc).where(KnowledgeDoc.id == payload.id))).scalar_one_or_none()
        if not doc:
            raise HTTPException(status_code=404, detail="Không tìm thấy tài liệu")
    else:
        doc = KnowledgeDoc(intent=payload.intent, title=payload.title, answer=payload.answer)
        db.add(doc)
    doc.intent = payload.intent
    doc.role_scope = payload.role_scope
    doc.title = payload.title
    doc.questions = payload.questions
    doc.answer = payload.answer
    doc.needs_confirmation = payload.needs_confirmation
    doc.is_approved = payload.is_approved if can_approve else False
    await db.commit()
    await ensure_retriever_loaded(db, force=True)
    return {"message": "Đã lưu kho tri thức", "is_approved": doc.is_approved}


@router.delete("/knowledge-docs/{doc_id}")
async def delete_knowledge_doc(doc_id: int, ctx: CurrentUserContext = Depends(require("manage_faq_approve")), db: AsyncSession = Depends(get_db)):
    await db.execute(delete(KnowledgeDoc).where(KnowledgeDoc.id == doc_id))
    await db.commit()
    await ensure_retriever_loaded(db, force=True)
    return {"message": "Đã xóa mục kho tri thức"}


@router.post("/knowledge-docs/retrain")
async def retrain_intent_model(ctx: CurrentUserContext = Depends(require("manage_faq_approve")), db: AsyncSession = Depends(get_db)):
    from scripts.train_intent import train_and_evaluate

    approved_chats = (
        await db.execute(select(ChatLog).where(ChatLog.approved_for_train == True))  # noqa: E712
    ).scalars().all()
    extra = [{"text": c.question, "intent": c.suggested_intent or c.predicted_intent} for c in approved_chats if (c.suggested_intent or c.predicted_intent)]
    result = train_and_evaluate(extra_samples=extra)

    # Mark old models inactive and insert new active model
    for m in (await db.execute(select(IntentModel))).scalars().all():
        m.is_active = False
    db.add(
        IntentModel(
            version=result["version"],
            macro_f1=result["macro_f1"],
            model_path=result["model_path"],
            confusion_matrix_path=result["confusion_matrix_path"],
            sample_count=result["sample_count"],
            is_active=True,
        )
    )
    await db.commit()
    # Hot-reload in memory
    intent_classifier.load_or_bootstrap()
    await ensure_retriever_loaded(db, force=True)
    return {"message": "Huấn luyện lại thành công", **result}


# === 10. Nguoi dung & phan quyen ===
class CreateStaffRequest(BaseModel):
    email: EmailStr
    full_name: str
    password: str
    role_code: str
    scope_type: str = "ALL"
    scope_value: str = "*"


class UpdateUserRoleScope(BaseModel):
    role_code: Optional[str] = None
    is_locked: Optional[bool] = None
    scope_type: Optional[str] = None
    scope_value: Optional[str] = None


@router.get("/users")
async def list_staff_users(ctx: CurrentUserContext = Depends(require("manage_staff_l2_l3")), db: AsyncSession = Depends(get_db)):
    users = (
        await db.execute(
            select(User)
            .options(selectinload(User.user_roles).selectinload(UserRole.role), selectinload(User.user_scopes))
            .order_by(User.id)
        )
    ).scalars().all()
    items = []
    for u in users:
        roles = [ur.role.code for ur in u.user_roles]
        if roles == ["CANDIDATE"]:
            continue
        items.append(
            {
                "id": u.id,
                "email": u.email,
                "full_name": u.full_name,
                "roles": roles,
                "scopes": [{"type": s.scope_type, "value": s.scope_value} for s in u.user_scopes],
                "is_locked": u.is_locked,
                "totp_enabled": u.totp_enabled,
                "last_login_at": u.last_login_at.isoformat() if u.last_login_at else None,
            }
        )
    return {"items": items}


@router.post("/users")
async def create_staff_user(payload: CreateStaffRequest, request: Request, ctx: CurrentUserContext = Depends(require("manage_staff_l2_l3")), db: AsyncSession = Depends(get_db)):
    if payload.role_code in ("SUPER_ADMIN", "ADMISSION_MANAGER") and not ctx.has_role("SUPER_ADMIN"):
        raise HTTPException(status_code=403, detail="Chỉ Quản trị hệ thống mới được tạo tài khoản cấp 0-1")

    exists = (await db.execute(select(User).where(User.email == payload.email.lower()))).scalar_one_or_none()
    if exists:
        raise HTTPException(status_code=400, detail="Email đã tồn tại")

    role = (await db.execute(select(Role).where(Role.code == payload.role_code))).scalar_one_or_none()
    if not role:
        raise HTTPException(status_code=400, detail="Vai trò không hợp lệ")

    u = User(
        email=payload.email.lower(),
        full_name=payload.full_name.strip(),
        full_name_unaccent=remove_accents(payload.full_name),
        password_hash=hash_password(payload.password),
        is_active=True,
    )
    db.add(u)
    await db.flush()
    db.add(UserRole(user_id=u.id, role_id=role.id))
    db.add(UserScope(user_id=u.id, scope_type=payload.scope_type, scope_value=payload.scope_value))
    await write_audit_log(db, actor_id=ctx.user.id, actor_email=ctx.user.email or "", action="CREATE_STAFF_USER", resource_type="user", resource_id=u.email or "", request=request)
    await db.commit()
    return {"id": u.id, "email": u.email}


@router.patch("/users/{user_id}")
async def update_staff_user(user_id: int, payload: UpdateUserRoleScope, request: Request, ctx: CurrentUserContext = Depends(require("manage_staff_l2_l3")), db: AsyncSession = Depends(get_db)):
    u = (await db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
    if not u:
        raise HTTPException(status_code=404, detail="Không tìm thấy người dùng")
    if payload.is_locked is not None:
        u.is_locked = payload.is_locked
    if payload.role_code is not None:
        if payload.role_code in ("SUPER_ADMIN", "ADMISSION_MANAGER") and not ctx.has_role("SUPER_ADMIN"):
            raise HTTPException(status_code=403, detail="Không có quyền gán vai trò cấp 0-1")
        role = (await db.execute(select(Role).where(Role.code == payload.role_code))).scalar_one_or_none()
        if role:
            await db.execute(delete(UserRole).where(UserRole.user_id == u.id))
            db.add(UserRole(user_id=u.id, role_id=role.id))
    if payload.scope_type is not None:
        await db.execute(delete(UserScope).where(UserScope.user_id == u.id))
        db.add(UserScope(user_id=u.id, scope_type=payload.scope_type, scope_value=payload.scope_value or "*"))
    await write_audit_log(db, actor_id=ctx.user.id, actor_email=ctx.user.email or "", action="UPDATE_STAFF_USER", resource_type="user", resource_id=str(user_id), request=request)
    await db.commit()
    from app.core.cache import cache_service

    await cache_service.delete_prefix(f"rbac:ctx:{user_id}")
    return {"message": "Đã cập nhật người dùng"}


# === 11. Nhat ky & cau hinh ===
class SystemConfigUpdate(BaseModel):
    alert_thresholds: Optional[dict] = None
    ai_advanced_enabled: Optional[bool] = None


@router.get("/audit-logs")
async def get_audit_logs(
    page: int = Query(1, ge=1),
    page_size: int = Query(30, ge=1, le=100),
    action: str = "",
    actor_email: str = "",
    ctx: CurrentUserContext = Depends(require("view_audit_logs", allow_roles=["REVIEWER", "SUPPORT"])),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(AuditLog).order_by(AuditLog.id.desc())
    if not ctx.has_permission("view_audit_logs"):
        stmt = stmt.where(AuditLog.actor_id == ctx.user.id)
    if action:
        stmt = stmt.where(AuditLog.action.ilike(f"%{action}%"))
    if actor_email:
        stmt = stmt.where(AuditLog.actor_email.ilike(f"%{actor_email}%"))

    rows = (await db.execute(stmt)).scalars().all()
    total = len(rows)
    start = (page - 1) * page_size
    return {
        "items": [
            {
                "id": r.id,
                "actor_email": r.actor_email,
                "action": r.action,
                "resource_type": r.resource_type,
                "resource_id": r.resource_id,
                "detail": r.detail,
                "ip": r.ip,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows[start : start + page_size]
        ],
        "total": total,
    }


@router.get("/config")
async def get_system_config(ctx: CurrentUserContext = Depends(require("view_audit_logs")), db: AsyncSession = Depends(get_db)):
    rows = (await db.execute(select(SystemSetting))).scalars().all()
    settings_map = {r.key: r.value for r in rows}
    return {
        "ocr_provider": settings.OCR_PROVIDER,
        "ocr_model_version": settings.OCR_MODEL_VERSION,
        "alert_thresholds": settings_map.get("alert_thresholds", {}),
        "ai_advanced_enabled": settings_map.get("ai_advanced_enabled", {"enabled": False}).get("enabled", False),
    }


@router.put("/config")
async def update_system_config(payload: SystemConfigUpdate, request: Request, ctx: CurrentUserContext = Depends(require("manage_system_config")), db: AsyncSession = Depends(get_db)):
    if payload.alert_thresholds is not None:
        row = (await db.execute(select(SystemSetting).where(SystemSetting.key == "alert_thresholds"))).scalar_one_or_none()
        if row:
            row.value = payload.alert_thresholds
        else:
            db.add(SystemSetting(key="alert_thresholds", value=payload.alert_thresholds))
    if payload.ai_advanced_enabled is not None:
        row = (await db.execute(select(SystemSetting).where(SystemSetting.key == "ai_advanced_enabled"))).scalar_one_or_none()
        if row:
            row.value = {"enabled": payload.ai_advanced_enabled}
        else:
            db.add(SystemSetting(key="ai_advanced_enabled", value={"enabled": payload.ai_advanced_enabled}))
    await write_audit_log(db, actor_id=ctx.user.id, actor_email=ctx.user.email or "", action="UPDATE_SYSTEM_CONFIG", resource_type="system", resource_id="config", request=request)
    await db.commit()
    from app.core.cache import cache_service

    await cache_service.delete_prefix("config:")
    return {"message": "Đã lưu cấu hình hệ thống"}
