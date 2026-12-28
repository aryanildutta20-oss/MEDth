"""Doctor Portal router: Alias ID/QR presence scanner, appointments, checkups, versioned Rx, operations & follow-ups."""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.audit import log_audit
from app.core.deps import AuthContext, get_current_auth, require_roles
from app.core.storage import storage
from app.db.session import get_db
from app.models.entities import (
    Appointment,
    Consultation,
    DiagnosticOrder,
    DiagnosticReport,
    Doctor,
    DoctorHospitalAffiliation,
    DoctorPresenceLog,
    FollowUpRecord,
    Hospital,
    Medication,
    MedicationAdherenceLog,
    MedicationSchedule,
    Notification,
    OperationRecord,
    Patient,
    PatientVaultDocument,
    PatientVital,
    Prescription,
    PrescriptionVersion,
)
from app.modules.consent.service import check_document_access

router = APIRouter(prefix="/doctors", tags=["Doctor Portal"])


class PresenceUpdatePayload(BaseModel):
    status: str  # On Duty | In Surgery | Break | Off Duty
    method: str = "alias_id"  # alias_id | qr_scan | manual
    alias_id_confirm: Optional[str] = None
    hospital_id: Optional[str] = None
    note: Optional[str] = None


class ConsultationNoteCreate(BaseModel):
    appointment_id: Optional[str] = None
    patient_id: str
    hospital_id: str
    chief_complaint: str = ""
    clinical_notes: str
    follow_up_notes: str = ""
    next_follow_up_date: Optional[str] = None
    routing_destination: str = "checkup"  # checkup | operation | discharged


class PrescriptionCreate(BaseModel):
    patient_id: str
    hospital_id: str
    consultation_id: Optional[str] = None
    diagnosis_summary: str
    instructions: str = ""
    routed_to: str = "checkup"  # checkup | operations
    items: list[dict] = []  # [{medicine_name, dosage, frequency, duration_days}]


class PrescriptionVersionUpdate(BaseModel):
    instructions: str
    items: list[dict] = []
    change_note: str = "Updated prescription version"


class OperationCreate(BaseModel):
    patient_id: str
    hospital_id: str
    prescription_id: Optional[str] = None
    procedure_name: str
    operation_date: str
    ot_room: str = "OT-02"
    notes: str = ""


class OperationStatusUpdate(BaseModel):
    status: str  # Active | Completed Successfully | Cancelled
    discharge_date: Optional[str] = None
    notes: Optional[str] = None


class FollowUpCreate(BaseModel):
    patient_id: str
    hospital_id: str
    operation_id: Optional[str] = None
    scheduled_date: str
    milestone_title: str
    notes: str = ""


def _require_doctor(auth: AuthContext, db: Session) -> Doctor:
    if not auth.doctor_id:
        raise HTTPException(status_code=403, detail="Doctor profile required")
    doc = db.query(Doctor).filter(Doctor.id == auth.doctor_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Doctor record not found")
    return doc


@router.get("/me/profile")
def doctor_profile(auth: AuthContext = Depends(require_roles("doctor")), db: Session = Depends(get_db)):
    doc = _require_doctor(auth, db)
    affs = (
        db.query(DoctorHospitalAffiliation, Hospital)
        .join(Hospital, DoctorHospitalAffiliation.hospital_id == Hospital.id)
        .filter(DoctorHospitalAffiliation.doctor_id == doc.id)
        .all()
    )
    history = (
        db.query(DoctorPresenceLog)
        .filter(DoctorPresenceLog.doctor_id == doc.id)
        .order_by(DoctorPresenceLog.recorded_at.desc())
        .limit(20)
        .all()
    )
    return {
        "id": doc.id,
        "alias_id": doc.alias_id,
        "full_name": doc.full_name,
        "qualifications": doc.qualifications,
        "specialty": doc.specialty,
        "medical_registration_id": doc.medical_registration_id,
        "primary_phone": doc.primary_phone,
        "secondary_phone": doc.secondary_phone,
        "verification_status": doc.verification_status,
        "presence_status": doc.presence_status,
        "chamber_timings": doc.chamber_timings,
        "consultation_fee": doc.consultation_fee,
        "hospitals": [
            {"id": h.id, "name": h.name, "city": h.city, "chamber_timings": aff.chamber_timings}
            for aff, h in affs
        ],
        "presence_history": [
            {
                "id": p.id,
                "status": p.status,
                "method": p.method,
                "note": p.note,
                "recorded_at": p.recorded_at.isoformat(),
            }
            for p in history
        ],
    }


@router.post("/me/presence")
def update_presence(
    payload: PresenceUpdatePayload,
    auth: AuthContext = Depends(require_roles("doctor")),
    db: Session = Depends(get_db),
):
    doc = _require_doctor(auth, db)
    valid = {"On Duty", "In Surgery", "Break", "Off Duty"}
    if payload.status not in valid:
        raise HTTPException(status_code=400, detail=f"Status must be one of {sorted(valid)}")
    if payload.alias_id_confirm and payload.alias_id_confirm.strip().upper() != doc.alias_id.upper():
        raise HTTPException(status_code=400, detail="Alias ID confirmation did not match your assigned ID")

    doc.presence_status = payload.status
    entry = DoctorPresenceLog(
        doctor_id=doc.id,
        hospital_id=payload.hospital_id,
        status=payload.status,
        method=payload.method,
        note=payload.note,
    )
    db.add(entry)
    log_audit(
        db,
        action="doctor.presence_updated",
        entity_type="doctor",
        entity_id=doc.id,
        actor_user_id=auth.user.id,
        actor_role="doctor",
        hospital_id=payload.hospital_id,
        metadata={"status": payload.status, "method": payload.method},
    )
    db.commit()
    db.refresh(entry)
    return {
        "doctor_id": doc.id,
        "alias_id": doc.alias_id,
        "presence_status": doc.presence_status,
        "recorded_at": entry.recorded_at.isoformat(),
    }


@router.get("/me/appointments")
def doctor_appointments(auth: AuthContext = Depends(require_roles("doctor")), db: Session = Depends(get_db)):
    doc = _require_doctor(auth, db)
    rows = (
        db.query(Appointment, Patient, Hospital)
        .join(Patient, Appointment.patient_id == Patient.id)
        .join(Hospital, Appointment.hospital_id == Hospital.id)
        .filter(Appointment.doctor_id == doc.id)
        .order_by(Appointment.appointment_date.desc(), Appointment.slot_time.asc())
        .all()
    )
    return [
        {
            "id": a.id,
            "hospital_id": h.id,
            "hospital_name": h.name,
            "patient_id": p.id,
            "patient_name": p.full_name,
            "patient_medth_uid": p.medth_uid,
            "patient_phone": p.phone,
            "patient_age": p.age,
            "appointment_date": a.appointment_date,
            "slot_time": a.slot_time,
            "appointment_type": a.appointment_type,
            "status": a.status,
            "reason": a.reason,
            "payment_status": a.payment_status,
            "video_room_id": a.video_room_id,
        }
        for a, p, h in rows
    ]


@router.patch("/me/appointments/{appointment_id}/status")
def update_appointment_status(
    appointment_id: str,
    body: dict,
    auth: AuthContext = Depends(require_roles("doctor")),
    db: Session = Depends(get_db),
):
    doc = _require_doctor(auth, db)
    new_status = body.get("status", "")
    valid = {"Scheduled", "Confirmed", "Completed", "Cancelled", "No Show"}
    if new_status not in valid:
        raise HTTPException(status_code=400, detail=f"Status must be one of {sorted(valid)}")
    appt = db.query(Appointment).filter(Appointment.id == appointment_id, Appointment.doctor_id == doc.id).first()
    if not appt:
        raise HTTPException(status_code=404, detail="Appointment not found")
    appt.status = new_status
    db.commit()
    return {"id": appt.id, "status": appt.status}


@router.get("/me/patients/{patient_id}/summary")
def doctor_patient_checkup_summary(
    patient_id: str,
    auth: AuthContext = Depends(require_roles("doctor")),
    db: Session = Depends(get_db),
):
    """Returns authorized clinical checkup view including adherence flags & consented vault docs."""
    doc = _require_doctor(auth, db)
    pat = db.query(Patient).filter(Patient.id == patient_id).first()
    if not pat:
        raise HTTPException(status_code=404, detail="Patient not found")

    consults = (
        db.query(Consultation)
        .filter(Consultation.patient_id == patient_id)
        .order_by(Consultation.created_at.desc())
        .all()
    )
    prescriptions = (
        db.query(Prescription)
        .filter(Prescription.patient_id == patient_id)
        .order_by(Prescription.issued_at.desc())
        .all()
    )
    vitals = (
        db.query(PatientVital)
        .filter(PatientVital.patient_id == patient_id)
        .order_by(PatientVital.recorded_date.asc())
        .all()
    )
    missed_doses = (
        db.query(MedicationAdherenceLog, Medication)
        .join(Medication, MedicationAdherenceLog.medication_id == Medication.id)
        .filter(
            MedicationAdherenceLog.patient_id == patient_id,
            MedicationAdherenceLog.status == "Missed",
        )
        .order_by(MedicationAdherenceLog.scheduled_for.desc())
        .limit(10)
        .all()
    )
    docs = db.query(PatientVaultDocument).filter(PatientVaultDocument.patient_id == patient_id).all()
    consented_docs = []
    for d in docs:
        allowed, consent_id, reason = check_document_access(
            db,
            doc=d,
            user_id=auth.user.id,
            role=auth.role,
            doctor_id=doc.id,
            action="view",
        )
        if allowed:
            consented_docs.append(
                {
                    "id": d.id,
                    "title": d.title,
                    "category": d.category,
                    "modality": d.modality,
                    "facility_name": d.facility_name,
                    "document_date": d.document_date,
                    "consent_id": consent_id,
                }
            )
    db.commit()
    return {
        "patient": {
            "id": pat.id,
            "medth_uid": pat.medth_uid,
            "full_name": pat.full_name,
            "age": pat.age,
            "sex": pat.sex,
            "blood_group": pat.blood_group,
            "phone": pat.phone,
            "emergency_contact_name": pat.emergency_contact_name,
            "emergency_contact_phone": pat.emergency_contact_phone,
        },
        "consultations": [
            {
                "id": c.id,
                "mode": c.mode,
                "chief_complaint": c.chief_complaint,
                "clinical_notes": c.clinical_notes,
                "follow_up_notes": c.follow_up_notes,
                "next_follow_up_date": c.next_follow_up_date,
                "routing_destination": c.routing_destination,
                "created_at": c.created_at.isoformat(),
            }
            for c in consults
        ],
        "prescriptions": [
            {
                "id": rx.id,
                "rx_reference": rx.rx_reference,
                "diagnosis_summary": rx.diagnosis_summary,
                "instructions": rx.instructions,
                "current_version": rx.current_version,
                "routed_to": rx.routed_to,
                "issued_at": rx.issued_at.isoformat(),
            }
            for rx in prescriptions
        ],
        "vitals": [
            {
                "recorded_date": v.recorded_date,
                "systolic_bp": v.systolic_bp,
                "diastolic_bp": v.diastolic_bp,
                "blood_glucose_mg_dl": v.blood_glucose_mg_dl,
                "heart_rate_bpm": v.heart_rate_bpm,
                "sleep_hours": v.sleep_hours,
                "activity_steps": v.activity_steps,
            }
            for v in vitals
        ],
        "missed_doses": [
            {
                "medicine_name": m.medicine_name,
                "dosage": m.dosage,
                "scheduled_for": log.scheduled_for.isoformat(),
                "note": log.note,
            }
            for log, m in missed_doses
        ],
        "consented_documents": consented_docs,
    }


@router.post("/me/consultations", status_code=201)
def create_consultation_note(
    payload: ConsultationNoteCreate,
    auth: AuthContext = Depends(require_roles("doctor")),
    db: Session = Depends(get_db),
):
    doc = _require_doctor(auth, db)
    c = Consultation(
        appointment_id=payload.appointment_id,
        hospital_id=payload.hospital_id,
        doctor_id=doc.id,
        patient_id=payload.patient_id,
        chief_complaint=payload.chief_complaint,
        clinical_notes=payload.clinical_notes,
        follow_up_notes=payload.follow_up_notes,
        next_follow_up_date=payload.next_follow_up_date,
        routing_destination=payload.routing_destination,
    )
    db.add(c)
    if payload.next_follow_up_date:
        db.add(
            FollowUpRecord(
                hospital_id=payload.hospital_id,
                doctor_id=doc.id,
                patient_id=payload.patient_id,
                scheduled_date=payload.next_follow_up_date,
                milestone_title="Post-consultation follow-up",
                notes=payload.follow_up_notes,
            )
        )
    db.commit()
    db.refresh(c)
    return {"id": c.id, "routing_destination": c.routing_destination, "next_follow_up_date": c.next_follow_up_date}


@router.get("/me/prescriptions")
def list_doctor_prescriptions(auth: AuthContext = Depends(require_roles("doctor")), db: Session = Depends(get_db)):
    doc = _require_doctor(auth, db)
    rows = (
        db.query(Prescription, Patient)
        .join(Patient, Prescription.patient_id == Patient.id)
        .filter(Prescription.doctor_id == doc.id)
        .order_by(Prescription.issued_at.desc())
        .all()
    )
    out = []
    for rx, pat in rows:
        versions = (
            db.query(PrescriptionVersion)
            .filter(PrescriptionVersion.prescription_id == rx.id)
            .order_by(PrescriptionVersion.version_number.desc())
            .all()
        )
        out.append(
            {
                "id": rx.id,
                "rx_reference": rx.rx_reference,
                "patient_id": pat.id,
                "patient_name": pat.full_name,
                "diagnosis_summary": rx.diagnosis_summary,
                "instructions": rx.instructions,
                "current_version": rx.current_version,
                "routed_to": rx.routed_to,
                "issued_at": rx.issued_at.isoformat(),
                "versions": [
                    {
                        "version_number": v.version_number,
                        "items": json.loads(v.items_json or "[]"),
                        "instructions": v.instructions,
                        "change_note": v.change_note,
                        "has_photo": bool(v.photo_storage_key),
                        "created_at": v.created_at.isoformat(),
                    }
                    for v in versions
                ],
            }
        )
    return out


@router.post("/me/prescriptions", status_code=201)
def create_prescription(
    payload: PrescriptionCreate,
    auth: AuthContext = Depends(require_roles("doctor")),
    db: Session = Depends(get_db),
):
    doc = _require_doctor(auth, db)
    pat = db.query(Patient).filter(Patient.id == payload.patient_id).first()
    if not pat:
        raise HTTPException(status_code=404, detail="Patient not found")
    hosp = db.query(Hospital).filter(Hospital.id == payload.hospital_id).first()
    rx_ref = f"RX-{uuid.uuid4().hex[:6].upper()}"

    # Auto-sync prescription record into Patient's Central Health Vault
    doc_bytes = json.dumps(
        {
            "rx_reference": rx_ref,
            "doctor": doc.full_name,
            "facility": hosp.name if hosp else "MEDth Clinic",
            "diagnosis": payload.diagnosis_summary,
            "instructions": payload.instructions,
            "items": payload.items,
        },
        indent=2,
    ).encode("utf-8")
    stored = storage.put_bytes(f"vault/{pat.id}", f"{rx_ref}.json", doc_bytes)
    vault_doc = PatientVaultDocument(
        patient_id=pat.id,
        originating_hospital_id=payload.hospital_id,
        uploaded_by_user_id=auth.user.id,
        title=f"Prescription {rx_ref} — {payload.diagnosis_summary}",
        category="prescription",
        modality="PDF",
        facility_name=hosp.name if hosp else "MEDth Clinic",
        document_date=datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        document_status="synced",
        storage_key=stored["storage_key"],
        storage_backend=stored["storage_backend"],
        content_type="application/json",
        size_bytes=stored["size_bytes"],
        checksum_sha256=stored["checksum_sha256"],
    )
    db.add(vault_doc)
    db.flush()

    rx = Prescription(
        hospital_id=payload.hospital_id,
        doctor_id=doc.id,
        patient_id=pat.id,
        consultation_id=payload.consultation_id,
        rx_reference=rx_ref,
        diagnosis_summary=payload.diagnosis_summary,
        instructions=payload.instructions,
        routed_to=payload.routed_to,
        vault_document_id=vault_doc.id,
    )
    db.add(rx)
    db.flush()
    db.add(
        PrescriptionVersion(
            prescription_id=rx.id,
            version_number=1,
            items_json=json.dumps(payload.items),
            instructions=payload.instructions,
            change_note="Initial prescription issued",
            created_by_user_id=auth.user.id,
        )
    )

    # Create Medication entries (pending_purchase triggers 24h unreceived reminder!)
    for item in payload.items:
        med = Medication(
            patient_id=pat.id,
            prescription_id=rx.id,
            prescribing_doctor_id=doc.id,
            medicine_name=item.get("medicine_name", "Prescribed Medicine"),
            dosage=item.get("dosage", "1 tablet"),
            frequency=item.get("frequency", "Once daily"),
            duration_days=int(item.get("duration_days", 7)),
            prescription_ref=rx_ref,
            received_status="pending_purchase",
        )
        db.add(med)
        db.flush()
        db.add(MedicationSchedule(medication_id=med.id, scheduled_time="09:00", meal_relation="After breakfast"))

    db.add(
        Notification(
            user_id=pat.user_id,
            category="prescription",
            title=f"New Prescription: {rx_ref}",
            message=f"{doc.full_name} issued a prescription and synced it to your Health Vault. Check availability in My Store.",
            action_route="/patient/prescriptions",
        )
    )
    log_audit(
        db,
        action="prescription.created_and_synced",
        entity_type="prescription",
        entity_id=rx.id,
        actor_user_id=auth.user.id,
        actor_role="doctor",
        hospital_id=payload.hospital_id,
        metadata={"rx_reference": rx_ref, "routed_to": payload.routed_to},
    )
    db.commit()
    return {"id": rx.id, "rx_reference": rx_ref, "vault_document_id": vault_doc.id, "routed_to": rx.routed_to}


@router.post("/me/prescriptions/{prescription_id}/versions", status_code=201)
def add_prescription_version(
    prescription_id: str,
    payload: PrescriptionVersionUpdate,
    auth: AuthContext = Depends(require_roles("doctor")),
    db: Session = Depends(get_db),
):
    doc = _require_doctor(auth, db)
    rx = db.query(Prescription).filter(Prescription.id == prescription_id, Prescription.doctor_id == doc.id).first()
    if not rx:
        raise HTTPException(status_code=404, detail="Prescription not found")
    next_ver = rx.current_version + 1
    rx.current_version = next_ver
    rx.instructions = payload.instructions
    db.add(
        PrescriptionVersion(
            prescription_id=rx.id,
            version_number=next_ver,
            items_json=json.dumps(payload.items),
            instructions=payload.instructions,
            change_note=payload.change_note,
            created_by_user_id=auth.user.id,
        )
    )
    db.commit()
    return {"prescription_id": rx.id, "current_version": next_ver}


@router.post("/me/prescriptions/{prescription_id}/photo")
async def upload_prescription_photo(
    prescription_id: str,
    file: UploadFile = File(...),
    change_note: str = Form("Uploaded prescription photograph"),
    auth: AuthContext = Depends(require_roles("doctor")),
    db: Session = Depends(get_db),
):
    doc = _require_doctor(auth, db)
    rx = db.query(Prescription).filter(Prescription.id == prescription_id, Prescription.doctor_id == doc.id).first()
    if not rx:
        raise HTTPException(status_code=404, detail="Prescription not found")
    content = await file.read()
    stored = storage.put_bytes(f"rx_photos/{rx.id}", file.filename or "rx.png", content)
    next_ver = rx.current_version + 1
    rx.current_version = next_ver
    db.add(
        PrescriptionVersion(
            prescription_id=rx.id,
            version_number=next_ver,
            instructions=rx.instructions,
            photo_storage_key=stored["storage_key"],
            change_note=change_note,
            created_by_user_id=auth.user.id,
        )
    )
    db.commit()
    return {"prescription_id": rx.id, "version_number": next_ver, "photo_uploaded": True}


@router.get("/me/operations")
def list_doctor_operations(auth: AuthContext = Depends(require_roles("doctor")), db: Session = Depends(get_db)):
    doc = _require_doctor(auth, db)
    rows = (
        db.query(OperationRecord, Patient, Hospital)
        .join(Patient, OperationRecord.patient_id == Patient.id)
        .join(Hospital, OperationRecord.hospital_id == Hospital.id)
        .filter(OperationRecord.doctor_id == doc.id)
        .order_by(OperationRecord.operation_date.desc())
        .all()
    )
    out = []
    for op, pat, hosp in rows:
        fups = (
            db.query(FollowUpRecord)
            .filter(FollowUpRecord.operation_id == op.id)
            .order_by(FollowUpRecord.scheduled_date.asc())
            .all()
        )
        out.append(
            {
                "id": op.id,
                "procedure_name": op.procedure_name,
                "operation_date": op.operation_date,
                "discharge_date": op.discharge_date,
                "status": op.status,
                "ot_room": op.ot_room,
                "notes": op.notes,
                "patient_id": pat.id,
                "patient_name": pat.full_name,
                "patient_medth_uid": pat.medth_uid,
                "hospital_name": hosp.name,
                "follow_ups": [
                    {
                        "id": f.id,
                        "scheduled_date": f.scheduled_date,
                        "milestone_title": f.milestone_title,
                        "status": f.status,
                        "notes": f.notes,
                    }
                    for f in fups
                ],
            }
        )
    return out


@router.post("/me/operations", status_code=201)
def create_operation(
    payload: OperationCreate,
    auth: AuthContext = Depends(require_roles("doctor")),
    db: Session = Depends(get_db),
):
    doc = _require_doctor(auth, db)
    op = OperationRecord(
        hospital_id=payload.hospital_id,
        doctor_id=doc.id,
        patient_id=payload.patient_id,
        prescription_id=payload.prescription_id,
        procedure_name=payload.procedure_name,
        operation_date=payload.operation_date,
        ot_room=payload.ot_room,
        notes=payload.notes,
    )
    db.add(op)
    db.flush()
    # Auto-create 3 post-op milestone follow-ups
    try:
        base_dt = datetime.strptime(payload.operation_date, "%Y-%m-%d")
    except ValueError:
        base_dt = datetime.now(timezone.utc)
    for offset, title in [(3, "Wound & Dressing Check"), (14, "Suture Review & Labs"), (30, "Full Recovery Assessment")]:
        db.add(
            FollowUpRecord(
                hospital_id=payload.hospital_id,
                doctor_id=doc.id,
                patient_id=payload.patient_id,
                operation_id=op.id,
                scheduled_date=(base_dt + timedelta(days=offset)).strftime("%Y-%m-%d"),
                milestone_title=title,
            )
        )
    db.commit()
    return {"id": op.id, "status": op.status}


@router.patch("/me/operations/{operation_id}")
def update_operation(
    operation_id: str,
    payload: OperationStatusUpdate,
    auth: AuthContext = Depends(require_roles("doctor")),
    db: Session = Depends(get_db),
):
    doc = _require_doctor(auth, db)
    op = db.query(OperationRecord).filter(OperationRecord.id == operation_id, OperationRecord.doctor_id == doc.id).first()
    if not op:
        raise HTTPException(status_code=404, detail="Operation not found")
    if payload.status not in {"Active", "Completed Successfully", "Cancelled"}:
        raise HTTPException(status_code=400, detail="Invalid operation status")
    op.status = payload.status
    if payload.discharge_date is not None:
        op.discharge_date = payload.discharge_date
    if payload.notes is not None:
        op.notes = payload.notes
    db.commit()
    return {"id": op.id, "status": op.status, "discharge_date": op.discharge_date}


@router.get("/me/follow-ups")
def list_doctor_follow_ups(auth: AuthContext = Depends(require_roles("doctor")), db: Session = Depends(get_db)):
    doc = _require_doctor(auth, db)
    rows = (
        db.query(FollowUpRecord, Patient)
        .join(Patient, FollowUpRecord.patient_id == Patient.id)
        .filter(FollowUpRecord.doctor_id == doc.id)
        .order_by(FollowUpRecord.scheduled_date.asc())
        .all()
    )
    return [
        {
            "id": f.id,
            "patient_name": p.full_name,
            "patient_id": p.id,
            "scheduled_date": f.scheduled_date,
            "milestone_title": f.milestone_title,
            "status": f.status,
            "reschedule_window_days": f.reschedule_window_days,
            "notes": f.notes,
        }
        for f, p in rows
    ]
