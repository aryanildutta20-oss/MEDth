"""Backend-enforced patient consent guard and append-only consent event ledger."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.orm import Session

from app.models.entities import (
    ConsentAccessEvent,
    ConsentRecord,
    DoctorHospitalAffiliation,
    PatientVaultDocument,
)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _ensure_aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def record_consent_event(
    db: Session,
    *,
    patient_id: str,
    accessor_user_id: str,
    accessor_role: str,
    action: str,
    consent_id: Optional[str] = None,
    document_id: Optional[str] = None,
    hospital_id: Optional[str] = None,
    reason: Optional[str] = None,
) -> ConsentAccessEvent:
    ev = ConsentAccessEvent(
        consent_id=consent_id,
        patient_id=patient_id,
        document_id=document_id,
        accessor_user_id=accessor_user_id,
        accessor_role=accessor_role,
        hospital_id=hospital_id,
        action=action,
        reason=reason,
    )
    db.add(ev)
    db.flush()
    return ev


def check_document_access(
    db: Session,
    *,
    doc: PatientVaultDocument,
    user_id: str,
    role: str,
    patient_id: Optional[str] = None,
    doctor_id: Optional[str] = None,
    hospital_id: Optional[str] = None,
    pharmacy_id: Optional[str] = None,
    action: str = "view",
) -> tuple[bool, Optional[str], str]:
    """Return (allowed, consent_id, reason)."""
    # 1. Patient owns their own Health Vault
    if role == "patient" and patient_id == doc.patient_id:
        record_consent_event(
            db,
            patient_id=doc.patient_id,
            accessor_user_id=user_id,
            accessor_role=role,
            document_id=doc.id,
            action=action,
            reason="Vault owner access",
        )
        return True, None, "owner"

    # 2. Platform admins cannot freely inspect clinical documents without explicit audit
    if role in ("platform_admin", "developer_ops"):
        record_consent_event(
            db,
            patient_id=doc.patient_id,
            accessor_user_id=user_id,
            accessor_role=role,
            document_id=doc.id,
            action="denied_no_consent",
            reason="Admin/Ops roles do not hold default clinical document read access",
        )
        return False, None, "privileged_ops_clinical_isolation"

    # 3. Check explicit active, unexpired patient consent records
    now = _utcnow()
    consents = (
        db.query(ConsentRecord)
        .filter(
            ConsentRecord.patient_id == doc.patient_id,
            ConsentRecord.status == "active",
        )
        .all()
    )

    # Determine affiliated hospital IDs for a doctor
    doc_hospital_ids = set()
    if doctor_id:
        affs = (
            db.query(DoctorHospitalAffiliation)
            .filter(
                DoctorHospitalAffiliation.doctor_id == doctor_id,
                DoctorHospitalAffiliation.is_active == True,  # noqa: E712
            )
            .all()
        )
        doc_hospital_ids = {a.hospital_id for a in affs}

    for c in consents:
        if _ensure_aware(c.expires_at) < now:
            c.status = "expired"
            db.flush()
            continue
        try:
            doc_ids = json.loads(c.document_ids_json or "[]")
        except json.JSONDecodeError:
            doc_ids = []
        if doc_ids and doc.id not in doc_ids:
            continue

        matched = False
        if doctor_id and c.grantee_doctor_id == doctor_id:
            matched = True
        elif doctor_id and c.grantee_hospital_id and c.grantee_hospital_id in doc_hospital_ids:
            matched = True
        elif hospital_id and c.grantee_hospital_id == hospital_id:
            matched = True
        elif pharmacy_id and c.grantee_pharmacy_id == pharmacy_id and c.scope == "pharmacy_rx":
            matched = True

        if matched:
            record_consent_event(
                db,
                consent_id=c.id,
                patient_id=doc.patient_id,
                accessor_user_id=user_id,
                accessor_role=role,
                document_id=doc.id,
                hospital_id=hospital_id or c.grantee_hospital_id,
                action=action,
                reason=f"Authorized via consent: {c.purpose}",
            )
            return True, c.id, "consent_granted"

    # 4. Denied if no active consent matches (even originating hospital requires active consent after revocation)
    record_consent_event(
        db,
        patient_id=doc.patient_id,
        accessor_user_id=user_id,
        accessor_role=role,
        document_id=doc.id,
        hospital_id=hospital_id,
        action="denied_no_consent",
        reason="No active unexpired patient consent for this document",
    )
    return False, None, "consent_required"
