"""Hospital A -> Hospital B Referral Architecture with legal archival retention (never unconditional hard-delete)."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.audit import log_audit
from app.core.deps import AuthContext, get_current_auth, require_roles
from app.core.security import utcnow
from app.db.session import get_db
from app.models.entities import (
    ConsentRecord,
    Doctor,
    Hospital,
    HospitalPatientDirectory,
    Notification,
    Patient,
    Referral,
)
from app.modules.consent.service import record_consent_event

router = APIRouter(prefix="/referrals", tags=["Hospital Referrals"])


class ReferralCreateRequest(BaseModel):
    patient_id: str
    referring_hospital_id: str
    receiving_hospital_id: str
    receiving_doctor_id: Optional[str] = None
    reason: str
    selected_document_ids: list[str] = Field(default_factory=list)


class ReferralConsentDecision(BaseModel):
    approve: bool
    selected_document_ids: list[str] = Field(default_factory=list)
    duration_days: int = 30


class ReferralReviewPayload(BaseModel):
    review_note: str


@router.get("")
def list_referrals(auth: AuthContext = Depends(get_current_auth), db: Session = Depends(get_db)):
    q = db.query(Referral)
    if auth.role == "patient":
        q = q.filter(Referral.patient_id == auth.patient_id)
    elif auth.role in ("hospital_admin", "hospital_staff"):
        q = q.filter(
            (Referral.referring_hospital_id == auth.hospital_id)
            | (Referral.receiving_hospital_id == auth.hospital_id)
        )
    elif auth.role == "doctor":
        q = q.filter(
            (Referral.referring_doctor_id == auth.doctor_id)
            | (Referral.receiving_doctor_id == auth.doctor_id)
        )

    rows = q.order_by(Referral.created_at.desc()).all()
    out = []
    for r in rows:
        pat = db.query(Patient).filter(Patient.id == r.patient_id).first()
        ha = db.query(Hospital).filter(Hospital.id == r.referring_hospital_id).first()
        hb = db.query(Hospital).filter(Hospital.id == r.receiving_hospital_id).first()
        d_ref = db.query(Doctor).filter(Doctor.id == r.referring_doctor_id).first()
        consent = db.query(ConsentRecord).filter(ConsentRecord.id == r.consent_id).first() if r.consent_id else None
        out.append(
            {
                "id": r.id,
                "patient_id": r.patient_id,
                "patient_name": pat.full_name if pat else "Patient",
                "patient_medth_uid": pat.medth_uid if pat else "",
                "referring_hospital_id": r.referring_hospital_id,
                "referring_hospital_name": ha.name if ha else "Hospital A",
                "receiving_hospital_id": r.receiving_hospital_id,
                "receiving_hospital_name": hb.name if hb else "Hospital B",
                "referring_doctor_name": d_ref.full_name if d_ref else "Doctor",
                "reason": r.reason,
                "selected_document_ids": json.loads(r.selected_document_ids_json or "[]"),
                "status": r.status,
                "consent_id": r.consent_id,
                "consent_status": consent.status if consent else "pending",
                "hospital_a_archived": r.hospital_a_archived,
                "receiving_review_note": r.receiving_review_note,
                "referral_date": r.referral_date,
            }
        )
    return out


@router.post("", status_code=201)
def create_referral(
    payload: ReferralCreateRequest,
    auth: AuthContext = Depends(require_roles("doctor", "hospital_admin")),
    db: Session = Depends(get_db),
):
    """STEP 2: Doctor at Hospital A initiates referral to Hospital B."""
    if payload.referring_hospital_id == payload.receiving_hospital_id:
        raise HTTPException(status_code=400, detail="Referring and receiving hospitals must be different")
    pat = db.query(Patient).filter(Patient.id == payload.patient_id).first()
    if not pat:
        raise HTTPException(status_code=404, detail="Patient not found")
    ha = db.query(Hospital).filter(Hospital.id == payload.referring_hospital_id).first()
    hb = db.query(Hospital).filter(Hospital.id == payload.receiving_hospital_id).first()
    if not ha or not hb:
        raise HTTPException(status_code=404, detail="Hospital not found")

    doc_id = auth.doctor_id
    if not doc_id:
        first_doc = db.query(Doctor).first()
        doc_id = first_doc.id if first_doc else ""

    r = Referral(
        patient_id=pat.id,
        referring_hospital_id=ha.id,
        receiving_hospital_id=hb.id,
        referring_doctor_id=doc_id,
        receiving_doctor_id=payload.receiving_doctor_id,
        reason=payload.reason.strip(),
        selected_document_ids_json=json.dumps(payload.selected_document_ids),
        status="Pending Patient Consent",
        referral_date=datetime.now(timezone.utc).strftime("%Y-%m-%d"),
    )
    db.add(r)
    db.flush()

    # STEP 3: Patient receives referral notification
    db.add(
        Notification(
            user_id=pat.user_id,
            category="referral",
            title=f"Referral Request: {ha.name} → {hb.name}",
            message=f"Please review and authorize which Health Vault records to share with {hb.name}. Reason: {r.reason}",
            action_route="/patient/consent",
        )
    )
    log_audit(
        db,
        action="referral.created",
        entity_type="referral",
        entity_id=r.id,
        actor_user_id=auth.user.id,
        actor_role=auth.role,
        hospital_id=ha.id,
        metadata={"receiving_hospital_id": hb.id},
    )
    db.commit()
    return {"id": r.id, "status": r.status}


@router.post("/{referral_id}/patient-consent")
def decide_referral_consent(
    referral_id: str,
    payload: ReferralConsentDecision,
    auth: AuthContext = Depends(require_roles("patient")),
    db: Session = Depends(get_db),
):
    """STEPS 4, 5 & 7: Patient authorizes selected records -> Hospital B gains access -> Hospital A active directory archived."""
    r = db.query(Referral).filter(Referral.id == referral_id, Referral.patient_id == auth.patient_id).first()
    if not r:
        raise HTTPException(status_code=404, detail="Referral not found")

    if not payload.approve:
        r.status = "Declined"
        db.commit()
        return {"id": r.id, "status": "Declined"}

    doc_ids = payload.selected_document_ids or json.loads(r.selected_document_ids_json or "[]")
    r.selected_document_ids_json = json.dumps(doc_ids)

    # Create explicit scoped ConsentRecord for Hospital B
    consent = ConsentRecord(
        patient_id=auth.patient_id,
        grantee_hospital_id=r.receiving_hospital_id,
        grantee_doctor_id=r.receiving_doctor_id,
        document_ids_json=json.dumps(doc_ids),
        scope="referral_bundle",
        purpose=f"Hospital referral care continuity: {r.reason}",
        status="active",
        expires_at=utcnow() + timedelta(days=payload.duration_days),
    )
    db.add(consent)
    db.flush()
    r.consent_id = consent.id
    r.status = "Authorized & Shared"

    record_consent_event(
        db,
        consent_id=consent.id,
        patient_id=auth.patient_id,
        accessor_user_id=auth.user.id,
        accessor_role="patient",
        hospital_id=r.receiving_hospital_id,
        action="grant",
        reason=f"Authorized referral #{r.id[:8]} to Hospital B",
    )

    # STEP 7: Update Hospital A active patient directory to restricted archival (NO hard deletion!)
    dir_a = (
        db.query(HospitalPatientDirectory)
        .filter(
            HospitalPatientDirectory.hospital_id == r.referring_hospital_id,
            HospitalPatientDirectory.patient_id == auth.patient_id,
        )
        .first()
    )
    if dir_a:
        dir_a.directory_status = "referred_archived"
        dir_a.archival_reason = (
            "Transferred via consented referral. Active copy removed from operational directory; "
            "medico-legal, billing, and receipt records preserved in restricted archival storage."
        )
        dir_a.archived_at = utcnow()
        dir_a.retention_until_year = utcnow().year + 7

    # Revoke unnecessary active central-vault consents for Hospital A
    old_consents = (
        db.query(ConsentRecord)
        .filter(
            ConsentRecord.patient_id == auth.patient_id,
            ConsentRecord.grantee_hospital_id == r.referring_hospital_id,
            ConsentRecord.status == "active",
        )
        .all()
    )
    for oc in old_consents:
        oc.status = "revoked"
        oc.revoked_at = utcnow()
        oc.revocation_reason = "Auto-revoked upon completed referral transfer (archival retention preserved)"

    # Add patient to Hospital B active directory
    dir_b = (
        db.query(HospitalPatientDirectory)
        .filter(
            HospitalPatientDirectory.hospital_id == r.receiving_hospital_id,
            HospitalPatientDirectory.patient_id == auth.patient_id,
        )
        .first()
    )
    if not dir_b:
        db.add(HospitalPatientDirectory(hospital_id=r.receiving_hospital_id, patient_id=auth.patient_id, directory_status="active"))
    else:
        dir_b.directory_status = "active"

    r.hospital_a_archived = True
    log_audit(
        db,
        action="referral.authorized_and_archived",
        entity_type="referral",
        entity_id=r.id,
        actor_user_id=auth.user.id,
        actor_role="patient",
        hospital_id=r.referring_hospital_id,
        metadata={
            "receiving_hospital_id": r.receiving_hospital_id,
            "consent_id": consent.id,
            "hospital_a_archived_legal_retention": True,
        },
    )
    db.commit()
    return {
        "id": r.id,
        "status": r.status,
        "consent_id": consent.id,
        "hospital_a_archived": True,
        "retention_notice": "Hospital A active directory updated; statutory medico-legal & billing records retained in restricted archive.",
    }


@router.post("/{referral_id}/receive-review")
def receiving_hospital_review(
    referral_id: str,
    payload: ReferralReviewPayload,
    auth: AuthContext = Depends(require_roles("doctor", "hospital_admin")),
    db: Session = Depends(get_db),
):
    """STEP 6: Receiving Hospital B reviews the authorized records."""
    r = db.query(Referral).filter(Referral.id == referral_id).first()
    if not r:
        raise HTTPException(status_code=404, detail="Referral not found")
    if auth.role == "hospital_admin" and r.receiving_hospital_id != auth.hospital_id:
        raise HTTPException(status_code=403, detail="Only receiving hospital can review this referral")
    r.status = "Reviewed by Receiving Hospital"
    r.receiving_review_note = payload.review_note.strip()
    log_audit(
        db,
        action="referral.reviewed_by_receiving_hospital",
        entity_type="referral",
        entity_id=r.id,
        actor_user_id=auth.user.id,
        actor_role=auth.role,
        hospital_id=r.receiving_hospital_id,
    )
    db.commit()
    return {"id": r.id, "status": r.status, "receiving_review_note": r.receiving_review_note}
