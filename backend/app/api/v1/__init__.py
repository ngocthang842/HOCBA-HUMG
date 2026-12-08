from fastapi import APIRouter

from app.api.v1 import auth, candidate, chat, public, staff_admin, staff_datacenter, staff_review, storage

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(public.router)
api_router.include_router(storage.router)
api_router.include_router(candidate.router)
api_router.include_router(staff_review.router)
api_router.include_router(staff_datacenter.router)
api_router.include_router(staff_admin.router)
api_router.include_router(chat.router)
