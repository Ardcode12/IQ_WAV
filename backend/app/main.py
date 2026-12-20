import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from app.config import get_settings
from app.database import engine, Base
from app.services.redis_service import close_redis
from app.routers import auth, projects, jobs, analysis, ws, export, sync_words

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: ensure upload dir exists
    os.makedirs(settings.upload_dir, exist_ok=True)
    yield
    # Shutdown
    await close_redis()


app = FastAPI(
    title="IQ_Wave — RF Signal Analysis Platform",
    description="Professional RF signal demodulation and analysis API",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routers
app.include_router(auth.router)
app.include_router(projects.router)
app.include_router(jobs.router)
app.include_router(analysis.router)
app.include_router(ws.router)
app.include_router(export.router)
app.include_router(sync_words.router)


@app.get("/api/health")
async def health():
    return {"status": "ok", "service": "IQ_Wave API"}
