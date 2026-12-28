"""Patient Consent Management router: grant, list, revoke, and view append-only access history."""
from __future__ import annotations

import json
from datetime import timedelta
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.audit import log_audit
from app.core.deps import AuthContext, require_roles
from app.core.security import utcnow
from app.db.session import get_db
from app.models.entities import (
    ConsentAccessEvent,
    ConsentRecord,
    Doctor,
    Hospital,
    Pharmacy,
)
from app.modules.consent.service import record_consent_event

router = APIRouter(prefix="/consent", tags=["Consent Management"])


class ConsentGrantRequest(BaseModel):
    grantee_hospital_id: Optional[str] = None
    grantee_doctor_id: Optional[str] = None
    grantee_pharmacy_id: Optional[str] = None
    document_ids: list[str] = Field(default_factory=list)
    scope: str = "selected_documents"
    purpose: str
    duration_days: int = Field(default=30, ge=1, le=365)


class ConsentRevokeRequest(BaseModel):
    reason: str = "Revoked by patient"


@router.get("/my-consents")
def list_my_consents(auth: AuthContext = Depends(require_roles("patient")), db: Session = Depends(get_db)):
    rows = (
        db.query(ConsentRecord)
        .filter(ConsentRecord.patient_id == auth.patient_id)
        .order_by(ConsentRecord.granted_at.desc())
        .all()
    )
    out = []
    for c in rows:
        hosp = db.query(Hospital).filter(Hospital.id == c.grantee_hospital_id).first() if c.grantee_hospital_id else None
        doc = db.query(Doctor).filter(Doctor.id == c.grantee_doctor_id).first() if c.grantee_doctor_id else None
        ph = db.query(Pharmacy).filter(Pharmacy.id == c.grantee_pharmacy_id).first() if c.grantee_pharmacy_id else None
        out.append(
            {
                "id": c.id,
                "grantee_hospital_id": c.grantee_hospital_id,
                "grantee_hospital_name": hosp.name if hosp else None,
                "grantee_doctor_id": c.grantee_doctor_id,
                "grantee_doctor_name": doc.full_name if doc else None,
                "grantee_pharmacy_id": c.grantee_pharmacy_id,
                "grantee_pharmacy_name": ph.name if ph else None,
                "document_ids": json.loads(c.document_ids_json or "[]"),
                "scope": c.scope,
                "purpose": c.purpose,
                "status": c.status,
                "granted_at": c.granted_at.isoformat(),
                "expires_at": c.expires_at.isoformat(),
                "revoked_at": c.revoked_at.isoformat() if c.revoked_at else None,
                "revocation_reason": c.revocation_reason,
            }
        )
    return out


@router.post("/grant", status_code=201)
def grant_consent(
    payload: ConsentGrantRequest,
    auth: AuthContext = Depends(require_roles("patient")),
    db: Session = Depends(get_db),
):
    if not (payload.grantee_hospital_id or payload.grantee_doctor_id or payload.grantee_pharmacy_id):
        raise HTTPException(status_code=400, detail="Select at least one hospital, doctor, or pharmacy grantee")

    c = ConsentRecord(
        patient_id=auth.patient_id,
        grantee_hospital_id=payload.grantee_hospital_id,
        grantee_doctor_id=payload.grantee_doctor_id,
        grantee_pharmacy_id=payload.grantee_pharmacy_id,
        document_ids_json=json.dumps(payload.document_ids),
        scope=payload.scope,
        purpose=payload.purpose.strip(),
        status="active",
        expires_at=utcnow() + timedelta(days=payload.duration_days),
    )
    db.add(c)
    db.flush()
    record_consent_event(
        db,
        consent_id=c.id,
        patient_id=auth.patient_id,
        accessor_user_id=auth.user.id,
        accessor_role="patient",
        hospital_id=payload.grantee_hospital_id,
        action="grant",
        reason=f"Granted access for: {payload.purpose}",
    )
    log_audit(
        db,
        action="consent.granted",
        entity_type="consent",
        entity_id=c.id,
        actor_user_id=auth.user.id,
        actor_role="patient",
        hospital_id=payload.grantee_hospital_id,
        metadata={"scope": payload.scope, "duration_days": payload.duration_days},
    )
    db.commit()
    return {"id": c.id, "status": c.status, "expires_at": c.expires_at.isoformat()}


@router.post("/{consent_id}/revoke")
def revoke_consent(
    consent_id: str,
    payload: ConsentRevokeRequest,
    auth: AuthContext = Depends(require_roles("patient")),
    db: Session = Depends(get_db),
):
    c = (
        db.query(ConsentRecord)
        .filter(ConsentRecord.id == consent_id, ConsentRecord.patient_id == auth.patient_id)
        .first()
    )
    if not c:
        raise HTTPException(status_code=404, detail="Consent record not found")
    c.status = "revoked"
    c.revoked_at = utcnow()
    c.revocation_reason = payload.reason
    record_consent_event(
        db,
        consent_id=c.id,
        patient_id=auth.patient_id,
        accessor_user_id=auth.user.id,
        accessor_role="patient",
        hospital_id=c.grantee_hospital_id,
        action="revoke",
        reason=payload.reason,
    )
    log_audit(
        db,
        action="consent.revoked",
        entity_type="consent",
        entity_id=c.id,
        actor_user_id=auth.user.id,
        actor_role="patient",
        hospital_id=c.grantee_hospital_id,
        metadata={"reason": payload.reason},
    )
    db.commit()
    return {"id": c.id, "status": "revoked", "revoked_at": c.revoked_at.isoformat()}


@router.get("/access-history")
def consent_access_history(auth: AuthContext = Depends(require_roles("patient")), db: Session = Depends(get_db)):
    rows = (
        db.query(ConsentAccessEvent)
        .filter(ConsentAccessEvent.patient_id == auth.patient_id)
        .order_by(ConsentAccessEvent.occurred_at.desc())
        .limit(50)
        .all()
    )
    return [
        {
            "id": e.id,
            "consent_id": e.consent_id,
            "document_id": e.document_id,
            "accessor_role": e.accessor_role,
            "hospital_id": e.hospital_id,
            "action": e.action,
            "reason": e.reason,
            "occurred_at": e.occurred_at.isoformat(),
        }
        for e in rows
    ]
