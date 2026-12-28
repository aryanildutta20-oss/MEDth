"""MEDth Modular Monolith FastAPI Entrypoint."""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pathlib import Path

from app.core.config import settings
from app.db.session import Base, engine
import app.models  # noqa: F401 - ensure all models are registered
from app.modules.abdm.router import router as abdm_router
from app.modules.admin_ops.router import router as admin_ops_router
from app.modules.ai_assistant.router import router as ai_router
from app.modules.appointments.router import router as appointments_router
from app.modules.auth.router import router as auth_router
from app.modules.consent.router import router as consent_router
from app.modules.diagnostics.router import router as diagnostics_router
from app.modules.doctors.router import router as doctors_router
from app.modules.hospitals.router import router as hospitals_router
from app.modules.medications.router import router as medications_router
from app.modules.notifications.router import router as notifications_router
from app.modules.patients.router import router as patients_router
from app.modules.pharmacy.router import router as pharmacy_router
from app.modules.referrals.router import router as referrals_router
from app.modules.vault.router import router as vault_router


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Create tables cleanly on local dev startup (PostgreSQL deployments use Alembic + RLS SQL)
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="MEDth API",
    version=settings.APP_VERSION,
    description=(
        "Unified, Privacy-First, Multilingual Healthcare Ecosystem API connecting "
        "Hospitals (tenant-isolated), Doctors, Patients (Central Health Vault & Consent), "
        "and Pharmacies (My Store)."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["X-MEDth-Architecture"] = "modular-monolith-v2.2"
    return response


@app.get("/health", tags=["Health"])
def health_check():
    return {
        "status": "healthy",
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "environment": settings.ENVIRONMENT,
        "database_mode": "postgresql_rls" if settings.is_postgres else "sqlite_local_dev",
        "storage_backend": settings.STORAGE_BACKEND,
        "abdm_enabled": settings.ABDM_ENABLED,
    }


API_PREFIX = "/api/v1"
for r in (
    auth_router,
    hospitals_router,
    doctors_router,
    patients_router,
    vault_router,
    consent_router,
    diagnostics_router,
    appointments_router,
    referrals_router,
    medications_router,
    pharmacy_router,
    ai_router,
    notifications_router,
    admin_ops_router,
    abdm_router,
):
    app.include_router(r, prefix=API_PREFIX)


@app.exception_handler(Exception)
async def safe_exception_handler(_request: Request, exc: Exception):
    if settings.DEBUG:
        return JSONResponse(status_code=500, content={"detail": str(exc)})
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


# Live preview static assets (MEDth logo, architecture infographic, zero-Node web portal)
_REPO_ROOT = Path(__file__).resolve().parents[2]
_FRONTEND_PUBLIC = _REPO_ROOT / "frontend" / "public"
_STATIC_DIR = Path(__file__).resolve().parent / "static"

if _FRONTEND_PUBLIC.exists():
    app.mount("/assets", StaticFiles(directory=str(_FRONTEND_PUBLIC)), name="assets")


@app.get("/", include_in_schema=False)
def serve_medth_preview():
    index_file = _STATIC_DIR / "index.html"
    if index_file.exists():
        return FileResponse(str(index_file))
    return {"message": "MEDth API is running. Visit /docs for OpenAPI documentation."}
