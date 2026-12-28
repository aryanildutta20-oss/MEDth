"""Central Patient Health Vault router: immutable documents, versions, signed URLs, consent enforcement."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.core.audit import log_audit
from app.core.deps import AuthContext, get_current_auth
from app.core.security import sign_file_url, verify_file_signature
from app.core.storage import storage
from app.db.session import get_db
from app.models.entities import DocumentVersion, Patient, PatientVaultDocument
from app.modules.consent.service import check_document_access

router = APIRouter(prefix="/vault", tags=["Patient Health Vault"])


@router.get("/documents")
def list_vault_documents(
    category: Optional[str] = None,
    facility: Optional[str] = None,
    patient_id: Optional[str] = None,
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
):
    target_patient_id = auth.patient_id if auth.role == "patient" else patient_id
    if not target_patient_id:
        raise HTTPException(status_code=400, detail="patient_id is required")

    q = db.query(PatientVaultDocument).filter(PatientVaultDocument.patient_id == target_patient_id)
    if category:
        q = q.filter(PatientVaultDocument.category == category)
    if facility:
        q = q.filter(PatientVaultDocument.facility_name.ilike(f"%{facility}%"))
    docs = q.order_by(PatientVaultDocument.document_date.desc(), PatientVaultDocument.created_at.desc()).all()

    results = []
    for d in docs:
        if auth.role == "patient" and auth.patient_id == target_patient_id:
            allowed = True
            consent_id = None
        else:
            allowed, consent_id, _ = check_document_access(
                db,
                doc=d,
                user_id=auth.user.id,
                role=auth.role,
                patient_id=auth.patient_id,
                doctor_id=auth.doctor_id,
                hospital_id=auth.hospital_id,
                pharmacy_id=auth.pharmacy_id,
                action="list_view",
            )
            if not allowed:
                continue

        sig, exp = sign_file_url(d.id, auth.user.id)
        results.append(
            {
                "id": d.id,
                "title": d.title,
                "category": d.category,
                "modality": d.modality,
                "facility_name": d.facility_name,
                "document_date": d.document_date,
                "document_status": d.document_status,
                "is_immutable": d.is_immutable,
                "current_version": d.current_version,
                "content_type": d.content_type,
                "size_bytes": d.size_bytes,
                "checksum_sha256": d.checksum_sha256,
                "dicom_viewer_ref": d.dicom_viewer_ref,
                "abdm_care_context_ref": d.abdm_care_context_ref,
                "consent_id": consent_id,
                "signed_preview_url": f"/api/v1/vault/documents/{d.id}/content?uid={auth.user.id}&exp={exp}&sig={sig}",
                "signed_url_expires_at": exp,
            }
        )
    db.commit()
    return results


@router.post("/documents", status_code=201)
async def upload_vault_document(
    title: str = Form(...),
    category: str = Form(...),
    modality: str = Form("PDF"),
    facility_name: str = Form("Self Uploaded"),
    document_date: str = Form(...),
    file: UploadFile = File(...),
    auth: AuthContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
):
    if auth.role != "patient" or not auth.patient_id:
        raise HTTPException(status_code=403, detail="Only patients upload directly to their personal Health Vault")
    content = await file.read()
    if len(content) > 20 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="File exceeds 20 MB limit")

    stored = storage.put_bytes(f"vault/{auth.patient_id}", file.filename or "record.pdf", content)
    doc = PatientVaultDocument(
        patient_id=auth.patient_id,
        uploaded_by_user_id=auth.user.id,
        title=title.strip(),
        category=category,
        modality=modality,
        facility_name=facility_name.strip(),
        document_date=document_date,
        document_status="uploaded",
        is_immutable=True,
        storage_key=stored["storage_key"],
        storage_backend=stored["storage_backend"],
        content_type=file.content_type or "application/octet-stream",
        size_bytes=stored["size_bytes"],
        checksum_sha256=stored["checksum_sha256"],
    )
    db.add(doc)
    db.flush()
    db.add(
        DocumentVersion(
            document_id=doc.id,
            version_number=1,
            storage_key=stored["storage_key"],
            checksum_sha256=stored["checksum_sha256"],
            uploaded_by_user_id=auth.user.id,
        )
    )
    log_audit(
        db,
        action="vault.document_uploaded",
        entity_type="vault_document",
        entity_id=doc.id,
        actor_user_id=auth.user.id,
        actor_role=auth.role,
        metadata={"category": category, "modality": modality},
    )
    db.commit()
    return {"id": doc.id, "title": doc.title, "checksum_sha256": doc.checksum_sha256, "is_immutable": True}


@router.get("/documents/{doc_id}/signed-url")
def get_signed_url(doc_id: str, auth: AuthContext = Depends(get_current_auth), db: Session = Depends(get_db)):
    doc = db.query(PatientVaultDocument).filter(PatientVaultDocument.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    allowed, consent_id, reason = check_document_access(
        db,
        doc=doc,
        user_id=auth.user.id,
        role=auth.role,
        patient_id=auth.patient_id,
        doctor_id=auth.doctor_id,
        hospital_id=auth.hospital_id,
        pharmacy_id=auth.pharmacy_id,
        action="download",
    )
    db.commit()
    if not allowed:
        raise HTTPException(status_code=403, detail=f"Access denied: {reason}")
    sig, exp = sign_file_url(doc.id, auth.user.id)
    return {
        "document_id": doc.id,
        "signed_url": f"/api/v1/vault/documents/{doc.id}/content?uid={auth.user.id}&exp={exp}&sig={sig}",
        "expires_at": exp,
        "consent_id": consent_id,
    }


@router.get("/documents/{doc_id}/content")
def serve_signed_document(
    doc_id: str,
    uid: str = Query(...),
    exp: int = Query(...),
    sig: str = Query(...),
    db: Session = Depends(get_db),
):
    if not verify_file_signature(doc_id, uid, exp, sig):
        raise HTTPException(status_code=403, detail="Signed URL is invalid or expired")
    doc = db.query(PatientVaultDocument).filter(PatientVaultDocument.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    data = storage.get_bytes(doc.storage_key, doc.storage_backend)
    if data is None:
        raise HTTPException(status_code=404, detail="Stored file payload not found")
    return Response(
        content=data,
        media_type=doc.content_type or "application/octet-stream",
        headers={
            "X-MEDth-Immutable": "true",
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, max-age=60",
        },
    )
