from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.core.config import get_settings
from app.core.database import SessionLocal
from app.services.patient_sync_worker import start_worker, stop_worker
from app.services.us_native_registry import ensure_samples_registered

settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    try:
        from app.db.migrate_clinical import migrate

        migrate()
    except Exception:
        pass
    db = SessionLocal()
    try:
        ensure_samples_registered(db)
    finally:
        db.close()
    start_worker()
    yield
    stop_worker()


app = FastAPI(title="Medical Imaging Platform API", version="0.2.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)