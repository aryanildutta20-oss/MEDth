"""Medication Adherence Tracker router: Taken/Missed/Skipped, 24h unreceived med alert, 1-week follow-up reschedule."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.deps import AuthContext, require_roles
from app.core.security import utcnow
from app.db.session import get_db
from app.models.entities import (
    Doctor,
    FollowUpRecord,
    Medication,
    MedicationAdherenceLog,
    MedicationSchedule,
)

router = APIRouter(prefix="/medications", tags=["Medication Adherence"])


class AdherenceLogRequest(BaseModel):
    status: str  # Taken | Missed | Skipped
    note: Optional[str] = None
    scheduled_for: Optional[str] = None


class FollowUpReschedulePayload(BaseModel):
    new_date: str


@router.get("/my")
def list_my_medications(auth: AuthContext = Depends(require_roles("patient")), db: Session = Depends(get_db)):
    meds = (
        db.query(Medication)
        .filter(Medication.patient_id == auth.patient_id, Medication.is_active == True)  # noqa: E712
        .order_by(Medication.created_at.desc())
        .all()
    )
    out = []
    for m in meds:
        doc = db.query(Doctor).filter(Doctor.id == m.prescribing_doctor_id).first() if m.prescribing_doctor_id else None
        schedules = db.query(MedicationSchedule).filter(MedicationSchedule.medication_id == m.id).all()
        logs = (
            db.query(MedicationAdherenceLog)
            .filter(MedicationAdherenceLog.medication_id == m.id)
            .order_by(MedicationAdherenceLog.scheduled_for.desc())
            .limit(14)
            .all()
        )
        taken_count = sum(1 for l in logs if l.status == "Taken")
        missed_count = sum(1 for l in logs if l.status == "Missed")
        adherence_rate = round((taken_count / len(logs)) * 100) if logs else 100
        prescribed_at = m.prescribed_at if m.prescribed_at.tzinfo else m.prescribed_at.replace(tzinfo=timezone.utc)
        hours_since = (utcnow() - prescribed_at).total_seconds() / 3600.0
        alert_24h = m.received_status == "pending_purchase" and hours_since >= 24.0

        out.append(
            {
                "id": m.id,
                "medicine_name": m.medicine_name,
                "dosage": m.dosage,
                "frequency": m.frequency,
                "duration_days": m.duration_days,
                "prescription_ref": m.prescription_ref,
                "prescribing_doctor_name": doc.full_name if doc else "Attending Physician",
                "received_status": m.received_status,
                "prescribed_at": m.prescribed_at.isoformat(),
                "hours_since_prescribed": round(hours_since, 1),
                "unreceived_24h_alert": alert_24h,
                "adherence_rate": adherence_rate,
                "missed_count": missed_count,
                "schedules": [
                    {"id": s.id, "scheduled_time": s.scheduled_time, "meal_relation": s.meal_relation, "reminder_enabled": s.reminder_enabled}
                    for s in schedules
                ],
                "history": [
                    {
                        "id": l.id,
                        "status": l.status,
                        "scheduled_for": l.scheduled_for.isoformat(),
                        "note": l.note,
                    }
                    for l in logs
                ],
            }
        )
    return out


@router.get("/alerts/24h")
def get_24h_unreceived_alerts(auth: AuthContext = Depends(require_roles("patient")), db: Session = Depends(get_db)):
    """Slide 6 & Slide 8: Unreceived medicine reminder after 24h with My Store link."""
    meds = (
        db.query(Medication)
        .filter(Medication.patient_id == auth.patient_id, Medication.received_status == "pending_purchase")
        .all()
    )
    alerts = []
    for m in meds:
        p_at = m.prescribed_at if m.prescribed_at.tzinfo else m.prescribed_at.replace(tzinfo=timezone.utc)
        hours = (utcnow() - p_at).total_seconds() / 3600.0
        if hours >= 24.0:
            alerts.append(
                {
                    "medication_id": m.id,
                    "medicine_name": m.medicine_name,
                    "prescription_ref": m.prescription_ref,
                    "hours_unreceived": round(hours, 1),
                    "store_link": "/pharmacy",
                    "message": f"{m.medicine_name} (Rx {m.prescription_ref}) has not been marked received after 24 hours.",
                }
            )
    return alerts


@router.post("/{medication_id}/mark-received")
def confirm_medication_received(
    medication_id: str,
    auth: AuthContext = Depends(require_roles("patient")),
    db: Session = Depends(get_db),
):
    """Confirming receipt starts adherence alarms & dose tracking."""
    m = db.query(Medication).filter(Medication.id == medication_id, Medication.patient_id == auth.patient_id).first()
    if not m:
        raise HTTPException(status_code=404, detail="Medication not found")
    m.received_status = "received"
    m.received_at = utcnow()
    db.commit()
    return {"id": m.id, "received_status": "received", "alarms_active": True}


@router.post("/{medication_id}/log-dose", status_code=201)
def log_medication_dose(
    medication_id: str,
    payload: AdherenceLogRequest,
    auth: AuthContext = Depends(require_roles("patient")),
    db: Session = Depends(get_db),
):
    if payload.status not in {"Taken", "Missed", "Skipped"}:
        raise HTTPException(status_code=400, detail="Status must be Taken, Missed, or Skipped")
    m = db.query(Medication).filter(Medication.id == medication_id, Medication.patient_id == auth.patient_id).first()
    if not m:
        raise HTTPException(status_code=404, detail="Medication not found")

    sched_dt = utcnow()
    if payload.scheduled_for:
        try:
            sched_dt = datetime.fromisoformat(payload.scheduled_for.replace("Z", "+00:00"))
        except ValueError:
            pass

    log = MedicationAdherenceLog(
        medication_id=m.id,
        patient_id=auth.patient_id,
        scheduled_for=sched_dt,
        status=payload.status,
        note=payload.note,
    )
    db.add(log)
    db.commit()
    db.refresh(log)
    return {"id": log.id, "status": log.status, "scheduled_for": log.scheduled_for.isoformat()}


@router.get("/follow-ups/my")
def list_my_follow_ups(auth: AuthContext = Depends(require_roles("patient")), db: Session = Depends(get_db)):
    rows = (
        db.query(FollowUpRecord, Doctor)
        .join(Doctor, FollowUpRecord.doctor_id == Doctor.id)
        .filter(FollowUpRecord.patient_id == auth.patient_id)
        .order_by(FollowUpRecord.scheduled_date.asc())
        .all()
    )
    return [
        {
            "id": f.id,
            "milestone_title": f.milestone_title,
            "doctor_name": d.full_name,
            "scheduled_date": f.scheduled_date,
            "status": f.status,
            "reschedule_window_days": f.reschedule_window_days,
            "notes": f.notes,
        }
        for f, d in rows
    ]


@router.patch("/follow-ups/{follow_up_id}/reschedule")
def reschedule_follow_up(
    follow_up_id: str,
    payload: FollowUpReschedulePayload,
    auth: AuthContext = Depends(require_roles("patient")),
    db: Session = Depends(get_db),
):
    f = (
        db.query(FollowUpRecord)
        .filter(FollowUpRecord.id == follow_up_id, FollowUpRecord.patient_id == auth.patient_id)
        .first()
    )
    if not f:
        raise HTTPException(status_code=404, detail="Follow-up not found")
    # Enforce 1-week reschedule window check softly with clear validation
    try:
        orig = datetime.strptime(f.scheduled_date, "%Y-%m-%d").date()
        nxt = datetime.strptime(payload.new_date, "%Y-%m-%d").date()
        if abs((nxt - orig).days) > f.reschedule_window_days:
            raise HTTPException(
                status_code=400,
                detail=f"Rescheduling must fall within the {f.reschedule_window_days}-day window of the scheduled date",
            )
    except ValueError:
        raise HTTPException(status_code=400, detail="Use YYYY-MM-DD date format")
    f.scheduled_date = payload.new_date
    f.status = "rescheduled"
    db.commit()
    return {"id": f.id, "scheduled_date": f.scheduled_date, "status": f.status}
