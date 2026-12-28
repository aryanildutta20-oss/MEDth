"""Separate Administrative & Developer Operations Router (NEVER linked in public navigation).

Separates:
- platform_admin: hospital onboarding, doctor/pharmacy verification, retention policies, account management
- developer_ops: infrastructure health, mTLS/VPN readiness status, audit stream inspection
"""
from __future__ import annotations

import json
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.audit import log_audit
from app.core.config import settings
from app.core.deps import AuthContext, require_roles
from app.db.session import get_db
from app.models.entities import (
    AuditLog,
    Doctor,
    Hospital,
    Patient,
    Pharmacy,
    RecordRetentionPolicy,
    User,
)

router = APIRouter(prefix="/ops/admin", tags=["Admin & Developer Operations (Private)"])


class HospitalOnboardRequest(BaseModel):
    code: str
    name: str
    contact_number: str
    address: str
    city: str
    state: str = "West Bengal"


class VerificationUpdate(BaseModel):
    status: str  # verified | rejected | pending


@router.get("/overview")
def ops_overview(
    auth: AuthContext = Depends(require_roles("platform_admin", "developer_ops")),
    db: Session = Depends(get_db),
):
    return {
        "operator_role": auth.role,
        "surface_warning": "Privileged Ops surface. Production requires VPN/SSH tunnel, mTLS client certs, WebAuthn/hardware MFA, and short-lived sessions.",
        "mtls_enforced": settings.ADMIN_MTLS_REQUIRED,
        "counts": {
            "hospitals": db.query(Hospital).count(),
            "doctors": db.query(Doctor).count(),
            "pending_doctors": db.query(Doctor).filter(Doctor.verification_status == "pending").count(),
            "patients": db.query(Patient).count(),
            "pharmacies": db.query(Pharmacy).count(),
            "audit_events": db.query(AuditLog).count(),
        },
        "infrastructure": {
            "environment": settings.ENVIRONMENT,
            "database_engine": "postgresql_rls" if settings.is_postgres else "sqlite_local_dev",
            "storage_backend": settings.STORAGE_BACKEND,
            "abdm_env": settings.ABDM_ENV,
            "abdm_enabled": settings.ABDM_ENABLED,
            "payment_provider": settings.PAYMENT_PROVIDER,
            "sms_provider": settings.SMS_PROVIDER,
            "session_ttl_minutes": settings.ADMIN_SESSION_EXPIRE_MINUTES,
        },
    }


@router.get("/doctors")
def list_all_doctors(
    auth: AuthContext = Depends(require_roles("platform_admin")),
    db: Session = Depends(get_db),
):
    docs = db.query(Doctor).order_by(Doctor.created_at.desc()).all()
    return [
        {
            "id": d.id,
            "alias_id": d.alias_id,
            "full_name": d.full_name,
            "qualifications": d.qualifications,
            "specialty": d.specialty,
            "medical_registration_id": d.medical_registration_id,
            "verification_status": d.verification_status,
            "presence_status": d.presence_status,
        }
        for d in docs
    ]


@router.patch("/doctors/{doctor_id}/verify")
def verify_doctor(
    doctor_id: str,
    payload: VerificationUpdate,
    auth: AuthContext = Depends(require_roles("platform_admin")),
    db: Session = Depends(get_db),
):
    if payload.status not in {"verified", "rejected", "pending"}:
        raise HTTPException(status_code=400, detail="Invalid verification status")
    d = db.query(Doctor).filter(Doctor.id == doctor_id).first()
    if not d:
        raise HTTPException(status_code=404, detail="Doctor not found")
    d.verification_status = payload.status
    u = db.query(User).filter(User.id == d.user_id).first()
    if u:
        u.is_verified = payload.status == "verified"
    log_audit(
        db,
        action="admin.doctor_verification_updated",
        entity_type="doctor",
        entity_id=d.id,
        actor_user_id=auth.user.id,
        actor_role=auth.role,
        metadata={"new_status": payload.status},
    )
    db.commit()
    return {"id": d.id, "verification_status": d.verification_status}


@router.post("/hospitals", status_code=201)
def onboard_hospital(
    payload: HospitalOnboardRequest,
    auth: AuthContext = Depends(require_roles("platform_admin")),
    db: Session = Depends(get_db),
):
    h = Hospital(
        code=payload.code.strip().upper(),
        name=payload.name.strip(),
        contact_number=payload.contact_number.strip(),
        address=payload.address.strip(),
        city=payload.city.strip(),
        state=payload.state.strip(),
        is_verified=True,
    )
    db.add(h)
    log_audit(
        db,
        action="admin.hospital_onboarded",
        entity_type="hospital",
        actor_user_id=auth.user.id,
        actor_role=auth.role,
        metadata={"code": h.code, "name": h.name},
    )
    db.commit()
    db.refresh(h)
    return {"id": h.id, "code": h.code, "name": h.name}


@router.get("/pharmacies")
def list_all_pharmacies(auth: AuthContext = Depends(require_roles("platform_admin")), db: Session = Depends(get_db)):
    rows = db.query(Pharmacy).order_by(Pharmacy.created_at.desc()).all()
    return [
        {
            "id": p.id,
            "name": p.name,
            "license_number": p.license_number,
            "area": p.area,
            "is_verified": p.is_verified,
            "is_active": p.is_active,
        }
        for p in rows
    ]


@router.patch("/pharmacies/{pharmacy_id}/verify")
def verify_pharmacy(
    pharmacy_id: str,
    payload: VerificationUpdate,
    auth: AuthContext = Depends(require_roles("platform_admin")),
    db: Session = Depends(get_db),
):
    p = db.query(Pharmacy).filter(Pharmacy.id == pharmacy_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Pharmacy not found")
    p.is_verified = payload.status == "verified"
    log_audit(
        db,
        action="admin.pharmacy_verification_updated",
        entity_type="pharmacy",
        entity_id=p.id,
        actor_user_id=auth.user.id,
        actor_role=auth.role,
        metadata={"verified": p.is_verified},
    )
    db.commit()
    return {"id": p.id, "is_verified": p.is_verified}


@router.get("/audit-logs")
def inspect_audit_logs(
    limit: int = 80,
    auth: AuthContext = Depends(require_roles("platform_admin", "developer_ops")),
    db: Session = Depends(get_db),
):
    rows = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(min(limit, 250)).all()
    return [
        {
            "id": a.id,
            "action": a.action,
            "entity_type": a.entity_type,
            "entity_id": a.entity_id,
            "actor_role": a.actor_role,
            "hospital_id": a.hospital_id,
            "outcome": a.outcome,
            "metadata": json.loads(a.metadata_json or "{}"),
            "created_at": a.created_at.isoformat(),
        }
        for a in rows
    ]


@router.get("/retention-policies")
def list_retention_policies(
    auth: AuthContext = Depends(require_roles("platform_admin", "developer_ops")),
    db: Session = Depends(get_db),
):
    rows = db.query(RecordRetentionPolicy).all()
    return [
        {
            "id": r.id,
            "record_category": r.record_category,
            "retention_years": r.retention_years,
            "archive_mode": r.archive_mode,
            "legal_basis": r.legal_basis,
            "auto_revoke_central_vault_access": r.auto_revoke_central_vault_access,
        }
        for r in rows
    ]
