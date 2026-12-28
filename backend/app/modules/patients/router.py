"""Patient Portal router: profile, vitals logging, preventive care, and Unified Health Timeline."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.deps import AuthContext, require_roles
from app.db.session import get_db
from app.models.entities import (
    Appointment,
    Consultation,
    DiagnosticReport,
    Doctor,
    FollowUpRecord,
    Hospital,
    Medication,
    MedicationAdherenceLog,
    OperationRecord,
    Patient,
    PatientProfile,
    PharmacyOrder,
    Prescription,
    Referral,
)

router = APIRouter(prefix="/patients", tags=["Patient Portal"])


class PatientProfileUpdate(BaseModel):
    full_name: Optional[str] = None
    date_of_birth: Optional[str] = None
    age: Optional[int] = None
    sex: Optional[str] = None
    address: Optional[str] = None
    blood_group: Optional[str] = None
    emergency_contact_name: Optional[str] = None
    emergency_contact_phone: Optional[str] = None
    allergies_summary: Optional[str] = None
    chronic_conditions_summary: Optional[str] = None
    preferred_pharmacy_area: Optional[str] = None


class VitalLogCreate(BaseModel):
    recorded_date: str
    systolic_bp: Optional[int] = None
    diastolic_bp: Optional[int] = None
    blood_glucose_mg_dl: Optional[float] = None
    heart_rate_bpm: Optional[int] = None
    sleep_hours: Optional[float] = None
    activity_steps: Optional[int] = None


def _require_patient(auth: AuthContext, db: Session) -> Patient:
    if not auth.patient_id:
        raise HTTPException(status_code=403, detail="Patient profile required")
    pat = db.query(Patient).filter(Patient.id == auth.patient_id).first()
    if not pat:
        raise HTTPException(status_code=404, detail="Patient not found")
    return pat


@router.get("/me/profile")
def get_my_profile(auth: AuthContext = Depends(require_roles("patient")), db: Session = Depends(get_db)):
    pat = _require_patient(auth, db)
    prof = db.query(PatientProfile).filter(PatientProfile.patient_id == pat.id).first()
    return {
        "id": pat.id,
        "medth_uid": pat.medth_uid,
        "abha_address": pat.abha_address,
        "full_name": pat.full_name,
        "phone": pat.phone,
        "date_of_birth": pat.date_of_birth,
        "age": pat.age,
        "sex": pat.sex,
        "address": pat.address,
        "blood_group": pat.blood_group,
        "emergency_contact_name": pat.emergency_contact_name,
        "emergency_contact_phone": pat.emergency_contact_phone,
        "allergies_summary": prof.allergies_summary if prof else "None reported",
        "chronic_conditions_summary": prof.chronic_conditions_summary if prof else "None reported",
        "preferred_pharmacy_area": prof.preferred_pharmacy_area if prof else "",
        "preventive_care_notes": prof.preventive_care_notes if prof else "",
        "vaccination_status_summary": prof.vaccination_status_summary if prof else "Up to date",
    }


@router.patch("/me/profile")
def update_my_profile(
    payload: PatientProfileUpdate,
    auth: AuthContext = Depends(require_roles("patient")),
    db: Session = Depends(get_db),
):
    pat = _require_patient(auth, db)
    prof = db.query(PatientProfile).filter(PatientProfile.patient_id == pat.id).first()
    if not prof:
        prof = PatientProfile(patient_id=pat.id)
        db.add(prof)
    for field in ("full_name", "date_of_birth", "age", "sex", "address", "blood_group", "emergency_contact_name", "emergency_contact_phone"):
        val = getattr(payload, field)
        if val is not None:
            setattr(pat, field, val)
    for field in ("allergies_summary", "chronic_conditions_summary", "preferred_pharmacy_area"):
        val = getattr(payload, field)
        if val is not None:
            setattr(prof, field, val)
    db.commit()
    return {"status": "updated"}


@router.get("/me/vitals")
def list_my_vitals(auth: AuthContext = Depends(require_roles("patient")), db: Session = Depends(get_db)):
    from app.models.entities import PatientVital

    pat = _require_patient(auth, db)
    rows = (
        db.query(PatientVital)
        .filter(PatientVital.patient_id == pat.id)
        .order_by(PatientVital.recorded_date.asc())
        .all()
    )
    return [
        {
            "id": v.id,
            "recorded_date": v.recorded_date,
            "systolic_bp": v.systolic_bp,
            "diastolic_bp": v.diastolic_bp,
            "blood_glucose_mg_dl": v.blood_glucose_mg_dl,
            "heart_rate_bpm": v.heart_rate_bpm,
            "sleep_hours": v.sleep_hours,
            "activity_steps": v.activity_steps,
            "source": v.source,
        }
        for v in rows
    ]


@router.post("/me/vitals", status_code=201)
def log_vital(
    payload: VitalLogCreate,
    auth: AuthContext = Depends(require_roles("patient")),
    db: Session = Depends(get_db),
):
    from app.models.entities import PatientVital

    pat = _require_patient(auth, db)
    v = PatientVital(
        patient_id=pat.id,
        recorded_date=payload.recorded_date,
        systolic_bp=payload.systolic_bp,
        diastolic_bp=payload.diastolic_bp,
        blood_glucose_mg_dl=payload.blood_glucose_mg_dl,
        heart_rate_bpm=payload.heart_rate_bpm,
        sleep_hours=payload.sleep_hours,
        activity_steps=payload.activity_steps,
    )
    db.add(v)
    db.commit()
    db.refresh(v)
    return {"id": v.id, "recorded_date": v.recorded_date}


@router.get("/me/prescriptions")
def list_my_prescriptions(auth: AuthContext = Depends(require_roles("patient")), db: Session = Depends(get_db)):
    pat = _require_patient(auth, db)
    rows = (
        db.query(Prescription, Doctor, Hospital)
        .join(Doctor, Prescription.doctor_id == Doctor.id)
        .join(Hospital, Prescription.hospital_id == Hospital.id)
        .filter(Prescription.patient_id == pat.id)
        .order_by(Prescription.issued_at.desc())
        .all()
    )
    return [
        {
            "id": rx.id,
            "rx_reference": rx.rx_reference,
            "doctor_name": d.full_name,
            "hospital_name": h.name,
            "diagnosis_summary": rx.diagnosis_summary,
            "instructions": rx.instructions,
            "current_version": rx.current_version,
            "routed_to": rx.routed_to,
            "vault_document_id": rx.vault_document_id,
            "issued_at": rx.issued_at.isoformat(),
        }
        for rx, d, h in rows
    ]


@router.get("/me/timeline")
def get_unified_health_timeline(
    category: Optional[str] = None,
    from_date: Optional[str] = None,
    to_date: Optional[str] = None,
    auth: AuthContext = Depends(require_roles("patient")),
    db: Session = Depends(get_db),
):
    """Unified chronological timeline across all 10 clinical & pharmacy event types."""
    pat = _require_patient(auth, db)
    events = []

    for a, d, h in (
        db.query(Appointment, Doctor, Hospital)
        .join(Doctor, Appointment.doctor_id == Doctor.id)
        .join(Hospital, Appointment.hospital_id == Hospital.id)
        .filter(Appointment.patient_id == pat.id)
        .all()
    ):
        events.append({
            "id": f"appt-{a.id}", "category": "appointment", "date": a.appointment_date,
            "title": f"Appointment with {d.full_name}", "subtitle": f"{h.name} · {a.appointment_type} · {a.status}",
            "status": a.status,
        })

    for c, d in (
        db.query(Consultation, Doctor).join(Doctor, Consultation.doctor_id == Doctor.id)
        .filter(Consultation.patient_id == pat.id).all()
    ):
        events.append({
            "id": f"cons-{c.id}", "category": "consultation", "date": c.created_at.strftime("%Y-%m-%d"),
            "title": f"Consultation — {c.chief_complaint or 'Clinical Review'}",
            "subtitle": f"{d.full_name} · {c.clinical_notes[:90]}",
            "status": c.routing_destination,
        })

    for rx, d in (
        db.query(Prescription, Doctor).join(Doctor, Prescription.doctor_id == Doctor.id)
        .filter(Prescription.patient_id == pat.id).all()
    ):
        events.append({
            "id": f"rx-{rx.id}", "category": "prescription", "date": rx.issued_at.strftime("%Y-%m-%d"),
            "title": f"Prescription {rx.rx_reference}", "subtitle": f"{d.full_name} · {rx.diagnosis_summary}",
            "status": f"v{rx.current_version}",
        })

    for rep in db.query(DiagnosticReport).filter(DiagnosticReport.patient_id == pat.id).all():
        events.append({
            "id": f"diag-{rep.id}", "category": "diagnostic", "date": rep.report_date,
            "title": f"{rep.modality}: {rep.title}", "subtitle": f"{rep.facility_name} · {rep.status}",
            "status": "red_flag" if rep.is_red_flagged else rep.status,
        })

    for op, h in (
        db.query(OperationRecord, Hospital).join(Hospital, OperationRecord.hospital_id == Hospital.id)
        .filter(OperationRecord.patient_id == pat.id).all()
    ):
        events.append({
            "id": f"op-{op.id}", "category": "operation", "date": op.operation_date,
            "title": f"Operation: {op.procedure_name}", "subtitle": f"{h.name} · {op.ot_room}",
            "status": op.status,
        })
        if op.discharge_date:
            events.append({
                "id": f"disc-{op.id}", "category": "discharge", "date": op.discharge_date,
                "title": f"Discharged — {op.procedure_name}", "subtitle": h.name, "status": "completed",
            })

    for ref, ha, hb in (
        db.query(Referral, Hospital, Hospital)
        .join(Hospital, Referral.referring_hospital_id == Hospital.id)
        .filter(Referral.patient_id == pat.id)
        .all()
    ):
        # Resolve receiving hospital cleanly
        hb_row = db.query(Hospital).filter(Hospital.id == ref.receiving_hospital_id).first()
        events.append({
            "id": f"ref-{ref.id}", "category": "referral", "date": ref.referral_date,
            "title": f"Referral: {ha.name} → {hb_row.name if hb_row else 'Hospital B'}",
            "subtitle": ref.reason, "status": ref.status,
        })

    for f in db.query(FollowUpRecord).filter(FollowUpRecord.patient_id == pat.id).all():
        events.append({
            "id": f"fup-{f.id}", "category": "follow_up", "date": f.scheduled_date,
            "title": f"Follow-up: {f.milestone_title}", "subtitle": f.notes or "Scheduled milestone",
            "status": f.status,
        })

    for ord_row in db.query(PharmacyOrder).filter(PharmacyOrder.patient_id == pat.id).all():
        events.append({
            "id": f"ph-{ord_row.id}", "category": "pharmacy", "date": ord_row.created_at.strftime("%Y-%m-%d"),
            "title": f"Pharmacy Order {ord_row.order_number}", "subtitle": f"₹{ord_row.total_amount:.2f} · {ord_row.payment_method}",
            "status": ord_row.order_status,
        })

    for log, med in (
        db.query(MedicationAdherenceLog, Medication)
        .join(Medication, MedicationAdherenceLog.medication_id == Medication.id)
        .filter(MedicationAdherenceLog.patient_id == pat.id)
        .order_by(MedicationAdherenceLog.scheduled_for.desc())
        .limit(20)
        .all()
    ):
        events.append({
            "id": f"adh-{log.id}", "category": "adherence", "date": log.scheduled_for.strftime("%Y-%m-%d"),
            "title": f"Dose {log.status}: {med.medicine_name}", "subtitle": f"{med.dosage} · {log.note or ''}",
            "status": log.status,
        })

    if category:
        events = [e for e in events if e["category"] == category]
    if from_date:
        events = [e for e in events if e["date"] >= from_date]
    if to_date:
        events = [e for e in events if e["date"] <= to_date]

    events.sort(key=lambda x: x["date"], reverse=True)
    return events
