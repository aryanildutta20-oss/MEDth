"""Appointments & Consultations router: booking, slot check, escrow simulation, cancellation/refund, chat & demo WebRTC."""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.adapters.external import payment_adapter, webrtc_adapter
from app.core.audit import log_audit
from app.core.deps import AuthContext, get_current_auth, require_roles
from app.db.session import get_db
from app.models.entities import (
    Appointment,
    Consultation,
    Department,
    Doctor,
    Hospital,
    HospitalPatientDirectory,
    Notification,
    Patient,
    Payment,
)

router = APIRouter(prefix="/appointments", tags=["Appointments & Consultations"])

DEFAULT_SLOTS = ["09:00", "09:30", "10:00", "10:30", "11:00", "11:30", "14:00", "14:30", "15:00", "16:00", "17:00"]


class AppointmentBookRequest(BaseModel):
    hospital_id: str
    department_id: Optional[str] = None
    doctor_id: str
    appointment_date: str
    slot_time: str
    appointment_type: str = "offline"  # online | offline | follow_up
    reason: str = ""
    payment_method: str = "ONLINE"  # ONLINE | PAY_AT_HOSPITAL


class RescheduleRequest(BaseModel):
    appointment_date: str
    slot_time: str


class ChatMessagePayload(BaseModel):
    text: str


@router.get("/slots")
def get_available_slots(doctor_id: str, date: str, db: Session = Depends(get_db)):
    booked = {
        a.slot_time
        for a in db.query(Appointment)
        .filter(
            Appointment.doctor_id == doctor_id,
            Appointment.appointment_date == date,
            Appointment.status != "Cancelled",
        )
        .all()
    }
    return {
        "doctor_id": doctor_id,
        "date": date,
        "slots": [{"time": s, "available": s not in booked} for s in DEFAULT_SLOTS],
    }


@router.get("/my")
def list_my_appointments(auth: AuthContext = Depends(require_roles("patient")), db: Session = Depends(get_db)):
    rows = (
        db.query(Appointment, Doctor, Hospital)
        .join(Doctor, Appointment.doctor_id == Doctor.id)
        .join(Hospital, Appointment.hospital_id == Hospital.id)
        .filter(Appointment.patient_id == auth.patient_id)
        .order_by(Appointment.appointment_date.desc(), Appointment.slot_time.desc())
        .all()
    )
    return [
        {
            "id": a.id,
            "hospital_id": h.id,
            "hospital_name": h.name,
            "doctor_id": d.id,
            "doctor_name": d.full_name,
            "doctor_specialty": d.specialty,
            "doctor_presence": d.presence_status,
            "appointment_date": a.appointment_date,
            "slot_time": a.slot_time,
            "appointment_type": a.appointment_type,
            "status": a.status,
            "reason": a.reason,
            "consultation_fee": a.consultation_fee,
            "payment_status": a.payment_status,
            "video_room_id": a.video_room_id,
            "upfront_payment_rules": h.upfront_payment_rules,
            "refund_policy": h.refund_policy,
        }
        for a, d, h in rows
    ]


@router.post("/book", status_code=201)
def book_appointment(
    payload: AppointmentBookRequest,
    auth: AuthContext = Depends(require_roles("patient")),
    db: Session = Depends(get_db),
):
    doc = db.query(Doctor).filter(Doctor.id == payload.doctor_id).first()
    hosp = db.query(Hospital).filter(Hospital.id == payload.hospital_id).first()
    if not doc or not hosp:
        raise HTTPException(status_code=404, detail="Hospital or doctor not found")

    conflict = (
        db.query(Appointment)
        .filter(
            Appointment.doctor_id == doc.id,
            Appointment.appointment_date == payload.appointment_date,
            Appointment.slot_time == payload.slot_time,
            Appointment.status != "Cancelled",
        )
        .first()
    )
    if conflict:
        raise HTTPException(status_code=409, detail="Selected slot is already booked")

    room_id = f"medth-demo-{uuid.uuid4().hex[:8]}" if payload.appointment_type == "online" else None
    charge = payment_adapter.charge(
        amount=doc.consultation_fee,
        method="ONLINE" if payload.payment_method == "ONLINE" else "UNPAID",
        description=f"Consultation with {doc.full_name} at {hosp.name}",
    )

    appt = Appointment(
        hospital_id=hosp.id,
        department_id=payload.department_id,
        doctor_id=doc.id,
        patient_id=auth.patient_id,
        appointment_date=payload.appointment_date,
        slot_time=payload.slot_time,
        appointment_type=payload.appointment_type,
        status="Confirmed" if payload.payment_method == "ONLINE" else "Scheduled",
        reason=payload.reason,
        consultation_fee=doc.consultation_fee,
        payment_status=charge["status"] if payload.payment_method == "ONLINE" else "Unpaid",
        video_room_id=room_id,
    )
    db.add(appt)
    db.flush()

    db.add(
        Payment(
            reference_type="appointment",
            reference_id=appt.id,
            hospital_id=hosp.id,
            patient_id=auth.patient_id,
            amount=doc.consultation_fee,
            method=payload.payment_method,
            status=appt.payment_status,
            is_simulated=charge["is_simulated"],
            provider=charge["provider"],
            description=charge["description"],
            receipt_number=f"REC-{uuid.uuid4().hex[:8].upper()}",
        )
    )

    # Ensure active directory entry at hospital
    existing_dir = (
        db.query(HospitalPatientDirectory)
        .filter(
            HospitalPatientDirectory.hospital_id == hosp.id,
            HospitalPatientDirectory.patient_id == auth.patient_id,
        )
        .first()
    )
    if not existing_dir:
        db.add(HospitalPatientDirectory(hospital_id=hosp.id, patient_id=auth.patient_id, directory_status="active"))
    else:
        existing_dir.directory_status = "active"

    # Notify doctor and patient
    db.add(
        Notification(
            user_id=doc.user_id,
            category="appointment",
            title=f"New Appointment: {payload.appointment_date} {payload.slot_time}",
            message=f"{auth.user.full_name} booked an {payload.appointment_type} consultation at {hosp.name}.",
            action_route="/doctor/appointments",
        )
    )
    db.add(
        Notification(
            user_id=auth.user.id,
            category="appointment",
            title="Appointment Confirmed (Simulated Escrow)" if payload.payment_method == "ONLINE" else "Appointment Scheduled",
            message=f"{doc.full_name} at {hosp.name} on {payload.appointment_date} at {payload.slot_time}.",
            action_route="/patient/appointments",
        )
    )
    log_audit(
        db,
        action="appointment.booked",
        entity_type="appointment",
        entity_id=appt.id,
        actor_user_id=auth.user.id,
        actor_role="patient",
        hospital_id=hosp.id,
    )
    db.commit()
    return {
        "id": appt.id,
        "status": appt.status,
        "payment_status": appt.payment_status,
        "video_room_id": appt.video_room_id,
        "payment_is_simulated": charge["is_simulated"],
    }


@router.post("/{appointment_id}/cancel")
def cancel_appointment(
    appointment_id: str,
    auth: AuthContext = Depends(require_roles("patient")),
    db: Session = Depends(get_db),
):
    appt = (
        db.query(Appointment)
        .filter(Appointment.id == appointment_id, Appointment.patient_id == auth.patient_id)
        .first()
    )
    if not appt:
        raise HTTPException(status_code=404, detail="Appointment not found")
    appt.status = "Cancelled"
    pay = db.query(Payment).filter(Payment.reference_type == "appointment", Payment.reference_id == appt.id).first()
    if pay and pay.status == "Paid":
        pay.status = "Refund Initiated"
        appt.payment_status = "Refund Initiated"
    db.commit()
    return {"id": appt.id, "status": "Cancelled", "payment_status": appt.payment_status}


@router.patch("/{appointment_id}/reschedule")
def reschedule_appointment(
    appointment_id: str,
    payload: RescheduleRequest,
    auth: AuthContext = Depends(require_roles("patient")),
    db: Session = Depends(get_db),
):
    appt = (
        db.query(Appointment)
        .filter(Appointment.id == appointment_id, Appointment.patient_id == auth.patient_id)
        .first()
    )
    if not appt:
        raise HTTPException(status_code=404, detail="Appointment not found")
    appt.appointment_date = payload.appointment_date
    appt.slot_time = payload.slot_time
    appt.status = "Confirmed"
    db.commit()
    return {"id": appt.id, "appointment_date": appt.appointment_date, "slot_time": appt.slot_time}


@router.get("/{appointment_id}/consultation-room")
def get_consultation_room(
    appointment_id: str,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
):
    appt = db.query(Appointment).filter(Appointment.id == appointment_id).first()
    if not appt:
        raise HTTPException(status_code=404, detail="Appointment not found")
    if auth.role == "patient" and appt.patient_id != auth.patient_id:
        raise HTTPException(status_code=403, detail="Access denied")
    if auth.role == "doctor" and appt.doctor_id != auth.doctor_id:
        raise HTTPException(status_code=403, detail="Access denied")

    cons = db.query(Consultation).filter(Consultation.appointment_id == appt.id).first()
    if not cons:
        cons = Consultation(
            appointment_id=appt.id,
            hospital_id=appt.hospital_id,
            doctor_id=appt.doctor_id,
            patient_id=appt.patient_id,
            mode="video_demo" if appt.appointment_type == "online" else "text",
            chief_complaint=appt.reason,
        )
        db.add(cons)
        db.commit()
        db.refresh(cons)

    return {
        "appointment_id": appt.id,
        "consultation_id": cons.id,
        "webrtc": webrtc_adapter.create_demo_room(appt.id),
        "messages": json.loads(cons.chat_messages_json or "[]"),
    }


@router.post("/{appointment_id}/chat")
def send_consultation_chat(
    appointment_id: str,
    payload: ChatMessagePayload,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
):
    appt = db.query(Appointment).filter(Appointment.id == appointment_id).first()
    if not appt:
        raise HTTPException(status_code=404, detail="Appointment not found")
    cons = db.query(Consultation).filter(Consultation.appointment_id == appt.id).first()
    if not cons:
        cons = Consultation(
            appointment_id=appt.id,
            hospital_id=appt.hospital_id,
            doctor_id=appt.doctor_id,
            patient_id=appt.patient_id,
            mode="text",
        )
        db.add(cons)
        db.flush()

    msgs = json.loads(cons.chat_messages_json or "[]")
    msg = {
        "sender_role": auth.role,
        "sender_name": auth.user.full_name,
        "text": payload.text.strip(),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    msgs.append(msg)
    cons.chat_messages_json = json.dumps(msgs)
    db.commit()
    return {"messages": msgs}
