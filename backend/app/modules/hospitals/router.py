"""Hospital Portal router: strict hospital_id tenant isolation on every operational endpoint."""
from __future__ import annotations

import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.adapters.external import payment_adapter
from app.core.audit import log_audit
from app.core.deps import AuthContext, enforce_hospital_tenant, get_current_auth, require_roles
from app.core.security import utcnow
from app.db.session import get_db
from app.models.entities import (
    Appointment,
    Department,
    Doctor,
    DoctorHospitalAffiliation,
    Hospital,
    HospitalPatientDirectory,
    OperationRecord,
    Patient,
    Payment,
    Prescription,
    Referral,
)

router = APIRouter(prefix="/hospitals", tags=["Hospital Portal"])


class DepartmentCreate(BaseModel):
    name: str
    description: str = ""
    contact_number: str = ""
    availability_status: str = "Open 24x7"


class PaymentStatusUpdate(BaseModel):
    status: str  # Paid | Unpaid | Pending | Refund Initiated | Refunded


# Public discovery endpoints (safe non-sensitive directory info only)
@router.get("/public")
def list_public_hospitals(city: Optional[str] = None, q: Optional[str] = None, db: Session = Depends(get_db)):
    query = db.query(Hospital).filter(Hospital.is_active == True, Hospital.is_verified == True)  # noqa: E712
    if city:
        query = query.filter(Hospital.city.ilike(f"%{city}%"))
    if q:
        query = query.filter((Hospital.name.ilike(f"%{q}%")) | (Hospital.address.ilike(f"%{q}%")))
    hospitals = query.order_by(Hospital.name).all()
    results = []
    for h in hospitals:
        dept_count = db.query(Department).filter(Department.hospital_id == h.id, Department.is_active == True).count()  # noqa: E712
        doc_count = db.query(DoctorHospitalAffiliation).filter(
            DoctorHospitalAffiliation.hospital_id == h.id, DoctorHospitalAffiliation.is_active == True  # noqa: E712
        ).count()
        results.append(
            {
                "id": h.id,
                "code": h.code,
                "name": h.name,
                "contact_number": h.contact_number,
                "emergency_number": h.emergency_number,
                "address": h.address,
                "city": h.city,
                "state": h.state,
                "google_maps_url": h.google_maps_url,
                "upfront_payment_rules": h.upfront_payment_rules,
                "refund_policy": h.refund_policy,
                "department_count": dept_count,
                "doctor_count": doc_count,
            }
        )
    return results


@router.get("/public/{hospital_id}/doctors")
def list_public_hospital_doctors(
    hospital_id: str,
    department_id: Optional[str] = None,
    db: Session = Depends(get_db),
):
    q = db.query(DoctorHospitalAffiliation, Doctor).join(
        Doctor, DoctorHospitalAffiliation.doctor_id == Doctor.id
    ).filter(
        DoctorHospitalAffiliation.hospital_id == hospital_id,
        DoctorHospitalAffiliation.is_active == True,  # noqa: E712
    )
    if department_id:
        q = q.filter(DoctorHospitalAffiliation.department_id == department_id)
    rows = q.all()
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
            "chamber_timings": aff.chamber_timings or d.chamber_timings,
            "department_id": aff.department_id,
            "consultation_fee": d.consultation_fee,
        }
        for aff, d in rows
    ]


@router.get("/public/{hospital_id}/departments")
def list_public_hospital_departments(hospital_id: str, db: Session = Depends(get_db)):
    depts = db.query(Department).filter(Department.hospital_id == hospital_id, Department.is_active == True).all()  # noqa: E712
    return [
        {
            "id": dep.id,
            "hospital_id": dep.hospital_id,
            "name": dep.name,
            "description": dep.description,
            "contact_number": dep.contact_number,
            "availability_status": dep.availability_status,
        }
        for dep in depts
    ]


# Tenant-isolated Hospital Portal endpoints
@router.get("/{hospital_id}/overview")
def hospital_overview(
    hospital_id: str,
    auth: AuthContext = Depends(require_roles("hospital_admin", "hospital_staff", "platform_admin", "developer_ops")),
    db: Session = Depends(get_db),
):
    enforce_hospital_tenant(auth, hospital_id)
    h = db.query(Hospital).filter(Hospital.id == hospital_id).first()
    if not h:
        raise HTTPException(status_code=404, detail="Hospital not found")

    dept_count = db.query(Department).filter(Department.hospital_id == hospital_id).count()
    doc_count = db.query(DoctorHospitalAffiliation).filter(
        DoctorHospitalAffiliation.hospital_id == hospital_id, DoctorHospitalAffiliation.is_active == True  # noqa: E712
    ).count()
    total_appointments = db.query(Appointment).filter(Appointment.hospital_id == hospital_id).count()
    active_ops = db.query(OperationRecord).filter(
        OperationRecord.hospital_id == hospital_id, OperationRecord.status == "Active"
    ).count()
    completed_ops = db.query(OperationRecord).filter(
        OperationRecord.hospital_id == hospital_id, OperationRecord.status == "Completed Successfully"
    ).count()
    active_patients = db.query(HospitalPatientDirectory).filter(
        HospitalPatientDirectory.hospital_id == hospital_id, HospitalPatientDirectory.directory_status == "active"
    ).count()
    pending_referrals = db.query(Referral).filter(
        (Referral.referring_hospital_id == hospital_id) | (Referral.receiving_hospital_id == hospital_id)
    ).count()

    return {
        "hospital": {
            "id": h.id,
            "code": h.code,
            "name": h.name,
            "contact_number": h.contact_number,
            "emergency_number": h.emergency_number,
            "email": h.email,
            "address": h.address,
            "city": h.city,
            "state": h.state,
            "google_maps_url": h.google_maps_url,
            "upfront_payment_rules": h.upfront_payment_rules,
            "refund_policy": h.refund_policy,
            "hfr_id": h.hfr_id,
        },
        "metrics": {
            "department_count": dept_count,
            "doctor_count": doc_count,
            "total_appointments": total_appointments,
            "active_operations": active_ops,
            "completed_operations": completed_ops,
            "active_patients": active_patients,
            "referrals_count": pending_referrals,
        },
    }


@router.get("/{hospital_id}/departments")
def get_hospital_departments(
    hospital_id: str,
    auth: AuthContext = Depends(require_roles("hospital_admin", "hospital_staff", "doctor", "platform_admin")),
    db: Session = Depends(get_db),
):
    if auth.role in ("hospital_admin", "hospital_staff"):
        enforce_hospital_tenant(auth, hospital_id)
    depts = db.query(Department).filter(Department.hospital_id == hospital_id).order_by(Department.name).all()
    out = []
    for dep in depts:
        doc_count = db.query(DoctorHospitalAffiliation).filter(
            DoctorHospitalAffiliation.hospital_id == hospital_id,
            DoctorHospitalAffiliation.department_id == dep.id,
            DoctorHospitalAffiliation.is_active == True,  # noqa: E712
        ).count()
        out.append(
            {
                "id": dep.id,
                "name": dep.name,
                "description": dep.description,
                "contact_number": dep.contact_number,
                "availability_status": dep.availability_status,
                "doctor_count": doc_count,
            }
        )
    return out


@router.post("/{hospital_id}/departments", status_code=201)
def create_department(
    hospital_id: str,
    payload: DepartmentCreate,
    auth: AuthContext = Depends(require_roles("hospital_admin", "platform_admin")),
    db: Session = Depends(get_db),
):
    enforce_hospital_tenant(auth, hospital_id)
    dep = Department(
        hospital_id=hospital_id,
        name=payload.name.strip(),
        description=payload.description.strip(),
        contact_number=payload.contact_number.strip(),
        availability_status=payload.availability_status,
    )
    db.add(dep)
    log_audit(
        db,
        action="hospital.department_created",
        entity_type="department",
        actor_user_id=auth.user.id,
        actor_role=auth.role,
        hospital_id=hospital_id,
        metadata={"name": dep.name},
    )
    db.commit()
    db.refresh(dep)
    return {"id": dep.id, "name": dep.name, "availability_status": dep.availability_status}


@router.get("/{hospital_id}/doctors")
def get_hospital_doctors(
    hospital_id: str,
    department_id: Optional[str] = None,
    auth: AuthContext = Depends(require_roles("hospital_admin", "hospital_staff", "platform_admin")),
    db: Session = Depends(get_db),
):
    enforce_hospital_tenant(auth, hospital_id)
    q = (
        db.query(DoctorHospitalAffiliation, Doctor, Department)
        .join(Doctor, DoctorHospitalAffiliation.doctor_id == Doctor.id)
        .outerjoin(Department, DoctorHospitalAffiliation.department_id == Department.id)
        .filter(DoctorHospitalAffiliation.hospital_id == hospital_id)
    )
    if department_id:
        q = q.filter(DoctorHospitalAffiliation.department_id == department_id)
    rows = q.all()
    out = []
    for aff, d, dep in rows:
        appt_count = db.query(Appointment).filter(
            Appointment.hospital_id == hospital_id, Appointment.doctor_id == d.id
        ).count()
        ops_count = db.query(OperationRecord).filter(
            OperationRecord.hospital_id == hospital_id, OperationRecord.doctor_id == d.id
        ).count()
        out.append(
            {
                "id": d.id,
                "alias_id": d.alias_id,
                "full_name": d.full_name,
                "qualifications": d.qualifications,
                "specialty": d.specialty,
                "medical_registration_id": d.medical_registration_id,
                "primary_phone": d.primary_phone,
                "secondary_phone": d.secondary_phone,
                "presence_status": d.presence_status,
                "verification_status": d.verification_status,
                "chamber_timings": aff.chamber_timings or d.chamber_timings,
                "department_id": dep.id if dep else None,
                "department_name": dep.name if dep else "General",
                "appointment_count": appt_count,
                "operations_count": ops_count,
                "consultation_fee": d.consultation_fee,
            }
        )
    return out


@router.get("/{hospital_id}/operations")
def get_hospital_operations(
    hospital_id: str,
    auth: AuthContext = Depends(require_roles("hospital_admin", "hospital_staff", "platform_admin")),
    db: Session = Depends(get_db),
):
    enforce_hospital_tenant(auth, hospital_id)
    rows = (
        db.query(OperationRecord, Doctor, Patient)
        .join(Doctor, OperationRecord.doctor_id == Doctor.id)
        .join(Patient, OperationRecord.patient_id == Patient.id)
        .filter(OperationRecord.hospital_id == hospital_id)
        .order_by(OperationRecord.operation_date.desc())
        .all()
    )
    return [
        {
            "id": op.id,
            "procedure_name": op.procedure_name,
            "operation_date": op.operation_date,
            "discharge_date": op.discharge_date,
            "status": op.status,
            "ot_room": op.ot_room,
            "doctor_name": doc.full_name,
            "patient_name": pat.full_name,
            "patient_medth_uid": pat.medth_uid,
            "notes": op.notes,
        }
        for op, doc, pat in rows
    ]


@router.get("/{hospital_id}/appointments")
def get_hospital_appointments(
    hospital_id: str,
    auth: AuthContext = Depends(require_roles("hospital_admin", "hospital_staff", "platform_admin")),
    db: Session = Depends(get_db),
):
    enforce_hospital_tenant(auth, hospital_id)
    rows = (
        db.query(Appointment, Doctor, Patient)
        .join(Doctor, Appointment.doctor_id == Doctor.id)
        .join(Patient, Appointment.patient_id == Patient.id)
        .filter(Appointment.hospital_id == hospital_id)
        .order_by(Appointment.appointment_date.desc(), Appointment.slot_time.desc())
        .all()
    )
    return [
        {
            "id": a.id,
            "appointment_date": a.appointment_date,
            "slot_time": a.slot_time,
            "appointment_type": a.appointment_type,
            "status": a.status,
            "payment_status": a.payment_status,
            "consultation_fee": a.consultation_fee,
            "doctor_name": d.full_name,
            "patient_name": p.full_name,
            "patient_medth_uid": p.medth_uid,
            "reason": a.reason,
        }
        for a, d, p in rows
    ]


@router.get("/{hospital_id}/patients")
def get_hospital_patient_directory(
    hospital_id: str,
    include_archived: bool = Query(False),
    auth: AuthContext = Depends(require_roles("hospital_admin", "hospital_staff", "platform_admin")),
    db: Session = Depends(get_db),
):
    enforce_hospital_tenant(auth, hospital_id)
    q = (
        db.query(HospitalPatientDirectory, Patient)
        .join(Patient, HospitalPatientDirectory.patient_id == Patient.id)
        .filter(HospitalPatientDirectory.hospital_id == hospital_id)
    )
    if not include_archived:
        q = q.filter(HospitalPatientDirectory.directory_status == "active")
    rows = q.order_by(HospitalPatientDirectory.updated_at.desc()).all()
    return [
        {
            "directory_id": row.id,
            "patient_id": p.id,
            "medth_uid": p.medth_uid,
            "full_name": p.full_name,
            "phone": p.phone,
            "directory_status": row.directory_status,
            "archival_reason": row.archival_reason,
            "archived_at": row.archived_at.isoformat() if row.archived_at else None,
            "retention_until_year": row.retention_until_year,
        }
        for row, p in rows
    ]


@router.get("/{hospital_id}/prescriptions")
def get_hospital_prescriptions(
    hospital_id: str,
    auth: AuthContext = Depends(require_roles("hospital_admin", "hospital_staff", "platform_admin")),
    db: Session = Depends(get_db),
):
    enforce_hospital_tenant(auth, hospital_id)
    rows = (
        db.query(Prescription, Doctor, Patient)
        .join(Doctor, Prescription.doctor_id == Doctor.id)
        .join(Patient, Prescription.patient_id == Patient.id)
        .filter(Prescription.hospital_id == hospital_id)
        .order_by(Prescription.issued_at.desc())
        .all()
    )
    return [
        {
            "id": rx.id,
            "rx_reference": rx.rx_reference,
            "doctor_name": doc.full_name,
            "patient_name": pat.full_name,
            "patient_medth_uid": pat.medth_uid,
            "diagnosis_summary": rx.diagnosis_summary,
            "routed_to": rx.routed_to,
            "current_version": rx.current_version,
            "issued_at": rx.issued_at.isoformat(),
        }
        for rx, doc, pat in rows
    ]


@router.get("/{hospital_id}/billing")
def get_hospital_billing(
    hospital_id: str,
    auth: AuthContext = Depends(require_roles("hospital_admin", "hospital_staff", "platform_admin")),
    db: Session = Depends(get_db),
):
    enforce_hospital_tenant(auth, hospital_id)
    rows = (
        db.query(Payment, Patient)
        .join(Patient, Payment.patient_id == Patient.id)
        .filter(Payment.hospital_id == hospital_id)
        .order_by(Payment.created_at.desc())
        .all()
    )
    summary = {"Paid": 0.0, "Unpaid": 0.0, "Pending": 0.0, "Refund Initiated": 0.0, "Refunded": 0.0}
    items = []
    for pay, pat in rows:
        if pay.status in summary:
            summary[pay.status] += pay.amount
        items.append(
            {
                "id": pay.id,
                "receipt_number": pay.receipt_number,
                "patient_name": pat.full_name,
                "patient_medth_uid": pat.medth_uid,
                "reference_type": pay.reference_type,
                "reference_id": pay.reference_id,
                "amount": pay.amount,
                "currency": pay.currency,
                "method": pay.method,
                "status": pay.status,
                "is_simulated": pay.is_simulated,
                "provider": pay.provider,
                "description": pay.description,
                "created_at": pay.created_at.isoformat(),
            }
        )
    return {"summary": summary, "payments": items, "mvp_notice": "Simulated escrow payment ledger for development."}


@router.patch("/{hospital_id}/billing/{payment_id}")
def update_billing_status(
    hospital_id: str,
    payment_id: str,
    payload: PaymentStatusUpdate,
    auth: AuthContext = Depends(require_roles("hospital_admin", "platform_admin")),
    db: Session = Depends(get_db),
):
    enforce_hospital_tenant(auth, hospital_id)
    valid = {"Paid", "Unpaid", "Pending", "Refund Initiated", "Refunded"}
    if payload.status not in valid:
        raise HTTPException(status_code=400, detail=f"Status must be one of {sorted(valid)}")
    pay = db.query(Payment).filter(Payment.id == payment_id, Payment.hospital_id == hospital_id).first()
    if not pay:
        raise HTTPException(status_code=404, detail="Payment record not found")

    if payload.status == "Refund Initiated":
        payment_adapter.initiate_refund(pay.receipt_number, pay.amount)
    pay.status = payload.status
    log_audit(
        db,
        action="billing.status_updated",
        entity_type="payment",
        entity_id=pay.id,
        actor_user_id=auth.user.id,
        actor_role=auth.role,
        hospital_id=hospital_id,
        metadata={"new_status": payload.status, "receipt": pay.receipt_number},
    )
    db.commit()
    return {"id": pay.id, "status": pay.status, "receipt_number": pay.receipt_number}


@router.get("/{hospital_id}/search")
def scoped_hospital_search(
    hospital_id: str,
    q: str = Query(..., min_length=1),
    auth: AuthContext = Depends(require_roles("hospital_admin", "hospital_staff", "platform_admin")),
    db: Session = Depends(get_db),
):
    """Role-scoped search strictly isolated to hospital_id."""
    enforce_hospital_tenant(auth, hospital_id)
    term = f"%{q.strip()}%"
    depts = db.query(Department).filter(Department.hospital_id == hospital_id, Department.name.ilike(term)).all()
    docs = (
        db.query(Doctor)
        .join(DoctorHospitalAffiliation, Doctor.id == DoctorHospitalAffiliation.doctor_id)
        .filter(DoctorHospitalAffiliation.hospital_id == hospital_id, Doctor.full_name.ilike(term))
        .all()
    )
    pats = (
        db.query(Patient, HospitalPatientDirectory)
        .join(HospitalPatientDirectory, Patient.id == HospitalPatientDirectory.patient_id)
        .filter(
            HospitalPatientDirectory.hospital_id == hospital_id,
            HospitalPatientDirectory.directory_status == "active",
            Patient.full_name.ilike(term),
        )
        .all()
    )
    return {
        "scope_hospital_id": hospital_id,
        "departments": [{"id": d.id, "name": d.name} for d in depts],
        "doctors": [{"id": d.id, "full_name": d.full_name, "specialty": d.specialty, "presence_status": d.presence_status} for d in docs],
        "patients": [{"id": p.id, "full_name": p.full_name, "medth_uid": p.medth_uid} for p, _ in pats],
    }
