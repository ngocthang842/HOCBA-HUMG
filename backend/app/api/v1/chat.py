import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.chat.handlers import handle_chat_query
from app.core.rbac import CurrentUserContext, get_optional_user_context, require_staff
from app.db.session import get_db
from app.models.operations import ChatLog

router = APIRouter(prefix="/chat", tags=["Assistant"])


class ChatAskRequest(BaseModel):
    question: str
    session_id: Optional[str] = None
    use_ai_advanced: bool = False


class ChatFeedbackRequest(BaseModel):
    chat_log_id: int
    feedback: str  # up | down


@router.post("/candidate/ask")
async def ask_candidate_assistant(
    payload: ChatAskRequest,
    ctx: Optional[CurrentUserContext] = Depends(get_optional_user_context),
    db: AsyncSession = Depends(get_db),
):
    sid = payload.session_id or uuid.uuid4().hex
    res = await handle_chat_query(db, question=payload.question, portal="candidate", ctx=ctx, use_ai_advanced=False)

    log = ChatLog(
        user_id=ctx.user.id if ctx else None,
        session_id=sid,
        portal="candidate",
        question=payload.question,
        predicted_intent=res["intent"],
        confidence=res["confidence"],
        answer=res["answer"],
        reference_data=res["reference_data"],
        needs_review=res["needs_support"],
    )
    db.add(log)
    await db.commit()
    return {"chat_log_id": log.id, "session_id": sid, **res}


@router.post("/candidate/feedback")
async def submit_chat_feedback(payload: ChatFeedbackRequest, db: AsyncSession = Depends(get_db)):
    if payload.feedback not in ("up", "down"):
        raise HTTPException(status_code=400, detail="Feedback phải là up hoặc down")
    log = (await db.execute(select(ChatLog).where(ChatLog.id == payload.chat_log_id))).scalar_one_or_none()
    if not log:
        raise HTTPException(status_code=404, detail="Không tìm thấy lịch sử chat")
    log.feedback = payload.feedback
    if payload.feedback == "down":
        log.needs_review = True
    await db.commit()
    return {"message": "Cảm ơn đánh giá của bạn"}


@router.post("/staff/ask")
async def ask_staff_assistant(
    payload: ChatAskRequest,
    ctx: CurrentUserContext = Depends(require_staff()),
    db: AsyncSession = Depends(get_db),
):
    sid = payload.session_id or uuid.uuid4().hex
    res = await handle_chat_query(
        db,
        question=payload.question,
        portal="staff",
        ctx=ctx,
        use_ai_advanced=payload.use_ai_advanced,
    )
    log = ChatLog(
        user_id=ctx.user.id,
        session_id=sid,
        portal="staff",
        question=payload.question,
        predicted_intent=res["intent"],
        confidence=res["confidence"],
        answer=res["answer"],
        reference_data=res["reference_data"],
    )
    db.add(log)
    await db.commit()
    return {"chat_log_id": log.id, "session_id": sid, **res}
