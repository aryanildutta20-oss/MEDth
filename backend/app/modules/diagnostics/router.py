"""Doctor Vitals & Lab Viewer router: 7-stage diagnostic orders, immutable reports, annotations, adherence overlay."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.adapters.external import dicom_adapter
from app.core.audit import log_audit
from app.core.deps import AuthContext, get_current_auth, require_roles
from app.core.security import sign_file_url
from app.core.storage import storage
from app.db.session import get_db
from app.models.entities import (
    ClinicalAnnotation,
    DIAGNOSTIC_ORDER_STAGES,
    DiagnosticOrder,
    DiagnosticReport,
    Doctor,
    Hospital,
    Medication,
    MedicationAdherenceLog,
    Notification,
    Patient,
    PatientVaultDocument,
    PatientVital,
)
from app.modules.consent.service import check_document_access

router = APIRouter(prefix="/diagnostics", tags=["Diagnostics & Lab Viewer"])


class DiagnosticOrderCreate(BaseModel):
    patient_id: str
    hospital_id: str
    test_title: str
    modality: str
    priority: str = "routine"
    notes: str = ""


class DiagnosticStageAdvance(BaseModel):
    new_status: str
    note: str = ""


class AnnotationCreate(BaseModel):
    observation: str
    red_flag: bool = False
    reviewed_status: str = "Reviewed"


@router.get("/stages")
def get_stages():
    return {"stages": DIAGNOSTIC_ORDER_STAGES}


@router.get("/orders")
def list_diagnostic_orders(
    patient_id: Optional[str] = None,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
):
    q = db.query(DiagnosticOrder, Patient, Hospital).join(
        Patient, DiagnosticOrder.patient_id == Patient.id
    ).join(Hospital, DiagnosticOrder.hospital_id == Hospital.id)

    if auth.role == "patient":
        q = q.filter(DiagnosticOrder.patient_id == auth.patient_id)
    elif auth.role == "doctor":
        q = q.filter(DiagnosticOrder.doctor_id == auth.doctor_id)
    elif auth.role in ("hospital_admin", "hospital_staff"):
        q = q.filter(DiagnosticOrder.hospital_id == auth.hospital_id)
    if patient_id and auth.role != "patient":
        q = q.filter(DiagnosticOrder.patient_id == patient_id)

    rows = q.order_by(DiagnosticOrder.created_at.desc()).all()
    return [
        {
            "id": o.id,
            "patient_id": p.id,
            "patient_name": p.full_name,
            "hospital_name": h.name,
            "test_title": o.test_title,
            "modality": o.modality,
            "priority": o.priority,
            "status": o.status,
            "stage_history": json.loads(o.stage_history_json or "[]"),
            "notes": o.notes,
            "created_at": o.created_at.isoformat(),
        }
        for o, p, h in rows
    ]


@router.post("/orders", status_code=201)
def create_diagnostic_order(
    payload: DiagnosticOrderCreate,
    auth: AuthContext = Depends(require_roles("doctor")),
    db: Session = Depends(get_db),
):
    now_iso = datetime.now(timezone.utc).isoformat()
    history = [{"stage": "Ordered", "timestamp": now_iso, "by": auth.user.full_name, "note": payload.notes}]
    o = DiagnosticOrder(
        hospital_id=payload.hospital_id,
        doctor_id=auth.doctor_id,
        patient_id=payload.patient_id,
        test_title=payload.test_title,
        modality=payload.modality,
        priority=payload.priority,
        status="Ordered",
        stage_history_json=json.dumps(history),
        notes=payload.notes,
    )
    db.add(o)
    db.commit()
    db.refresh(o)
    return {"id": o.id, "status": o.status, "stage_history": history}


@router.patch("/orders/{order_id}/stage")
def advance_order_stage(
    order_id: str,
    payload: DiagnosticStageAdvance,
    auth: AuthContext = Depends(require_roles("doctor", "hospital_admin", "hospital_staff")),
    db: Session = Depends(get_db),
):
    if payload.new_status not in DIAGNOSTIC_ORDER_STAGES:
        raise HTTPException(status_code=400, detail=f"Invalid stage. Valid stages: {DIAGNOSTIC_ORDER_STAGES}")
    o = db.query(DiagnosticOrder).filter(DiagnosticOrder.id == order_id).first()
    if not o:
        raise HTTPException(status_code=404, detail="Diagnostic order not found")
    if auth.role in ("hospital_admin", "hospital_staff") and o.hospital_id != auth.hospital_id:
        raise HTTPException(status_code=403, detail="Cross-tenant access denied")

    history = json.loads(o.stage_history_json or "[]")
    history.append(
        {
            "stage": payload.new_status,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "by": auth.user.full_name,
            "role": auth.role,
            "note": payload.note,
        }
    )
    o.status = payload.new_status
    o.stage_history_json = json.dumps(history)
    log_audit(
        db,
        action="diagnostic.stage_updated",
        entity_type="diagnostic_order",
        entity_id=o.id,
        actor_user_id=auth.user.id,
        actor_role=auth.role,
        hospital_id=o.hospital_id,
        metadata={"new_status": payload.new_status},
    )
    db.commit()
    return {"id": o.id, "status": o.status, "stage_history": history}


@router.get("/reports")
def list_diagnostic_reports(
    patient_id: Optional[str] = None,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
):
    q = db.query(DiagnosticReport, PatientVaultDocument, Patient).join(
        PatientVaultDocument, DiagnosticReport.vault_document_id == PatientVaultDocument.id
    ).join(Patient, DiagnosticReport.patient_id == Patient.id)

    if auth.role == "patient":
        q = q.filter(DiagnosticReport.patient_id == auth.patient_id)
    elif patient_id:
        q = q.filter(DiagnosticReport.patient_id == patient_id)

    rows = q.order_by(DiagnosticReport.report_date.desc()).all()
    results = []
    for rep, vdoc, pat in rows:
        if auth.role != "patient":
            allowed, _, _ = check_document_access(
                db,
                doc=vdoc,
                user_id=auth.user.id,
                role=auth.role,
                doctor_id=auth.doctor_id,
                hospital_id=auth.hospital_id,
                action="view",
            )
            if not allowed:
                continue

        annotations = (
            db.query(ClinicalAnnotation, Doctor)
            .join(Doctor, ClinicalAnnotation.doctor_id == Doctor.id)
            .filter(ClinicalAnnotation.report_id == rep.id)
            .order_by(ClinicalAnnotation.version_number.desc())
            .all()
        )
        sig, exp = sign_file_url(vdoc.id, auth.user.id)
        results.append(
            {
                "id": rep.id,
                "order_id": rep.order_id,
                "vault_document_id": vdoc.id,
                "patient_id": pat.id,
                "patient_name": pat.full_name,
                "title": rep.title,
                "modality": rep.modality,
                "report_date": rep.report_date,
                "facility_name": rep.facility_name,
                "status": rep.status,
                "is_red_flagged": rep.is_red_flagged,
                "is_immutable_original": vdoc.is_immutable,
                "content_type": vdoc.content_type,
                "checksum_sha256": vdoc.checksum_sha256,
                "signed_preview_url": f"/api/v1/vault/documents/{vdoc.id}/content?uid={auth.user.id}&exp={exp}&sig={sig}",
                "dicom_metadata": dicom_adapter.build_viewer_metadata(vdoc.id, rep.modality, vdoc.storage_key),
                "annotations": [
                    {
                        "id": a.id,
                        "doctor_name": d.full_name,
                        "observation": a.observation,
                        "red_flag": a.red_flag,
                        "reviewed_status": a.reviewed_status,
                        "version_number": a.version_number,
                        "created_at": a.created_at.isoformat(),
                    }
                    for a, d in annotations
                ],
            }
        )
    db.commit()
    return results


@router.post("/reports/{report_id}/annotations", status_code=201)
def add_clinical_annotation(
    report_id: str,
    payload: AnnotationCreate,
    auth: AuthContext = Depends(require_roles("doctor")),
    db: Session = Depends(get_db),
):
    rep = db.query(DiagnosticReport).filter(DiagnosticReport.id == report_id).first()
    if not rep:
        raise HTTPException(status_code=404, detail="Diagnostic report not found")
    existing_count = db.query(ClinicalAnnotation).filter(ClinicalAnnotation.report_id == report_id).count()
    ann = ClinicalAnnotation(
        report_id=report_id,
        doctor_id=auth.doctor_id,
        observation=payload.observation.strip(),
        red_flag=payload.red_flag,
        reviewed_status=payload.reviewed_status,
        version_number=existing_count + 1,
    )
    db.add(ann)
    rep.status = "Doctor Reviewed"
    if payload.red_flag:
        rep.is_red_flagged = True
    log_audit(
        db,
        action="diagnostic.annotation_added",
        entity_type="diagnostic_report",
        entity_id=rep.id,
        actor_user_id=auth.user.id,
        actor_role="doctor",
        hospital_id=rep.hospital_id,
        metadata={"red_flag": payload.red_flag, "version": ann.version_number},
    )
    db.commit()
    return {"id": ann.id, "version_number": ann.version_number, "red_flag": ann.red_flag, "report_status": rep.status}


@router.post("/reports/upload", status_code=201)
async def upload_diagnostic_report(
    patient_id: str = Form(...),
    hospital_id: str = Form(...),
    title: str = Form(...),
    modality: str = Form(...),
    order_id: Optional[str] = Form(None),
    file: UploadFile = File(...),
    auth: AuthContext = Depends(require_roles("doctor", "hospital_admin", "hospital_staff")),
    db: Session = Depends(get_db),
):
    pat = db.query(Patient).filter(Patient.id == patient_id).first()
    if not pat:
        raise HTTPException(status_code=404, detail="Patient not found")
    hosp = db.query(Hospital).filter(Hospital.id == hospital_id).first()
    content = await file.read()
    stored = storage.put_bytes(f"diagnostics/{patient_id}", file.filename or "report.pdf", content)

    cat_map = {
        "MRI": "mri",
        "CT": "ct_scan",
        "X-Ray": "xray",
        "Ultrasound": "ultrasound",
        "Blood": "blood_report",
    }
    vdoc = PatientVaultDocument(
        patient_id=patient_id,
        originating_hospital_id=hospital_id,
        uploaded_by_user_id=auth.user.id,
        title=title,
        category=cat_map.get(modality, "lab_report"),
        modality=modality,
        facility_name=hosp.name if hosp else "Diagnostic Centre",
        document_date=datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        document_status="synced",
        is_immutable=True,
        storage_key=stored["storage_key"],
        storage_backend=stored["storage_backend"],
        content_type=file.content_type or "application/pdf",
        size_bytes=stored["size_bytes"],
        checksum_sha256=stored["checksum_sha256"],
    )
    db.add(vdoc)
    db.flush()

    rep = DiagnosticReport(
        order_id=order_id,
        vault_document_id=vdoc.id,
        hospital_id=hospital_id,
        patient_id=patient_id,
        title=title,
        modality=modality,
        report_date=vdoc.document_date,
        facility_name=vdoc.facility_name,
        status="Report Uploaded",
    )
    db.add(rep)

    if order_id:
        ord_row = db.query(DiagnosticOrder).filter(DiagnosticOrder.id == order_id).first()
        if ord_row:
            hist = json.loads(ord_row.stage_history_json or "[]")
            hist.append({"stage": "Report Uploaded", "timestamp": datetime.now(timezone.utc).isoformat(), "by": auth.user.full_name})
            ord_row.status = "Report Uploaded"
            ord_row.stage_history_json = json.dumps(hist)

    db.add(
        Notification(
            user_id=pat.user_id,
            category="diagnostic",
            title=f"New {modality} Report Synced",
            message=f"{title} from {vdoc.facility_name} has been synced to your central Health Vault.",
            action_route="/patient/vault",
        )
    )
    db.commit()
    return {"report_id": rep.id, "vault_document_id": vdoc.id, "checksum_sha256": vdoc.checksum_sha256}


@router.get("/patients/{patient_id}/context")
def get_side_by_side_clinical_context(
    patient_id: str,
    auth: AuthContext = Depends(require_roles("doctor", "patient")),
    db: Session = Depends(get_db),
):
    """Slide 7: Side-by-side vitals trends + red missed-dose adherence overlay."""
    if auth.role == "patient" and auth.patient_id != patient_id:
        raise HTTPException(status_code=403, detail="Access denied")
    vitals = (
        db.query(PatientVital)
        .filter(PatientVital.patient_id == patient_id)
        .order_by(PatientVital.recorded_date.asc())
        .all()
    )
    missed = (
        db.query(MedicationAdherenceLog, Medication)
        .join(Medication, MedicationAdherenceLog.medication_id == Medication.id)
        .filter(
            MedicationAdherenceLog.patient_id == patient_id,
            MedicationAdherenceLog.status == "Missed",
        )
        .order_by(MedicationAdherenceLog.scheduled_for.desc())
        .all()
    )
    return {
        "patient_id": patient_id,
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
        "missed_dose_alerts": [
            {
                "id": log.id,
                "medicine_name": med.medicine_name,
                "dosage": med.dosage,
                "scheduled_for": log.scheduled_for.isoformat(),
                "note": log.note,
            }
            for log, med in missed
        ],
    }
