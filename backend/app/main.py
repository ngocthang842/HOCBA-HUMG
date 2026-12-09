from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.v1 import api_router
from app.chat.intent_classifier import intent_classifier
from app.core.config import ROOT_DIR, settings


@asynccontextmanager
async def lifespan(app: FastAPI):
    intent_classifier.load_or_bootstrap()
    from app.services.cloud_bootstrap import ensure_cloud_ready

    await ensure_cloud_ready()
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_origin_regex=r"https?://.*\.(trycloudflare\.com|ngrok-free\.app|vercel\.app|onrender\.com|hf\.space)",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def security_headers_middleware(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Content-Security-Policy"] = (
        "frame-ancestors 'self' https://huggingface.co https://*.hf.space https://*.vercel.app"
    )
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "ocr_provider": settings.OCR_PROVIDER,
        "db_mode": "postgresql" if settings.is_postgres else "sqlite",
    }


assets_dir = ROOT_DIR / "assets"
if assets_dir.exists():
    app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

app.include_router(api_router, prefix="/api/v1")
