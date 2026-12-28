"""Normalized SQLAlchemy 2.0 domain models for MEDth (38 entities).

Covers:
- Identity, RBAC, Sessions, OTP, WebAuthn-ready credentials
- Hospitals, Departments, Hospital Staff (strict hospital_id tenant isolation)
- Doctors, Credentials, Affiliations, Presence History
- Patients, Profiles, Health Vault Documents & Versions
- Consent Records & Append-Only Access Events
- Appointments, Consultations, Prescriptions & Versions
- Operations & Follow-Up Records
- Diagnostic Orders, Reports, Clinical Annotations, Patient Vitals
- Medications, Schedules, Adherence Logs
- Pharmacies, Inventory, Stock Enquiries, Pharmacy Orders
- Payments, Notifications, Referrals, Audit Logs, Retention Policies
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


def _uuid() -> str:
    return str(uuid.uuid4())


def _now() -> datetime:
    return datetime.now(timezone.utc)


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_now, onupdate=_now, nullable=False
    )


# ---------------------------------------------------------------------------
# 1. Roles, Users, Sessions, OTP Challenges
# ---------------------------------------------------------------------------
class Role(Base):
    __tablename__ = "roles"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    # Roles: patient, doctor, hospital_admin, hospital_staff, pharmacist, platform_admin, developer_ops
    description: Mapped[str] = mapped_column(String(255), default="")


class User(Base, TimestampMixin):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    username: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    email: Mapped[Optional[str]] = mapped_column(String(180), unique=True, nullable=True, index=True)
    phone: Mapped[Optional[str]] = mapped_column(String(32), unique=True, nullable=True, index=True)
    full_name: Mapped[str] = mapped_column(String(180), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(512), nullable=False)
    role_name: Mapped[str] = mapped_column(String(40), ForeignKey("roles.name"), nullable=False, index=True)
    preferred_language: Mapped[str] = mapped_column(String(8), default="en", nullable=False)  # en|hi|bn
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    webauthn_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    webauthn_credential_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    last_login_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # Tenant scopes (null for global patient / platform_admin / developer_ops)
    hospital_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("hospitals.id", ondelete="SET NULL"), nullable=True, index=True
    )
    pharmacy_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("pharmacies.id", ondelete="SET NULL"), nullable=True, index=True
    )


class UserSession(Base, TimestampMixin):
    __tablename__ = "sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True)
    refresh_token_hash: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    replaced_by_session_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    ip_address: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    user_agent: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    step_up_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class OTPChallenge(Base):
    __tablename__ = "otp_challenges"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    target: Mapped[str] = mapped_column(String(180), nullable=False, index=True)  # phone or username
    purpose: Mapped[str] = mapped_column(String(40), nullable=False)  # login | recovery | step_up
    code_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    consumed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)


# ---------------------------------------------------------------------------
# 2. Hospitals, Departments, Hospital Staff (Tenant-Isolated)
# ---------------------------------------------------------------------------
class Hospital(Base, TimestampMixin):
    __tablename__ = "hospitals"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    contact_number: Mapped[str] = mapped_column(String(40), nullable=False)
    emergency_number: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    email: Mapped[Optional[str]] = mapped_column(String(180), nullable=True)
    address: Mapped[str] = mapped_column(Text, nullable=False)
    city: Mapped[str] = mapped_column(String(100), nullable=False)
    state: Mapped[str] = mapped_column(String(100), default="West Bengal", nullable=False)
    google_maps_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    hfr_id: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)  # ABDM Health Facility Registry (future)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    upfront_payment_rules: Mapped[str] = mapped_column(
        Text,
        default="Online consultation fee held in escrow until appointment completion. Full refund if cancelled >= 4 hours prior.",
    )
    refund_policy: Mapped[str] = mapped_column(
        Text,
        default="Refunds initiated within 2 business hours of cancellation and settled in 5-7 business days (simulated in MVP).",
    )

    departments: Mapped[list["Department"]] = relationship(back_populates="hospital")


class Department(Base, TimestampMixin):
    __tablename__ = "departments"
    __table_args__ = (UniqueConstraint("hospital_id", "name", name="uq_dept_hospital_name"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    hospital_id: Mapped[str] = mapped_column(String(36), ForeignKey("hospitals.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(140), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="")
    contact_number: Mapped[str] = mapped_column(String(40), default="")
    availability_status: Mapped[str] = mapped_column(String(40), default="Open 24x7")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    hospital: Mapped["Hospital"] = relationship(back_populates="departments")


class HospitalStaff(Base, TimestampMixin):
    __tablename__ = "hospital_staff"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    hospital_id: Mapped[str] = mapped_column(String(36), ForeignKey("hospitals.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True)
    department_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("departments.id", ondelete="SET NULL"))
    staff_title: Mapped[str] = mapped_column(String(100), default="Operations Coordinator")
    can_view_billing: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    can_view_clinical_summary: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


# ---------------------------------------------------------------------------
# 3. Doctors, Credentials, Affiliations, Presence History
# ---------------------------------------------------------------------------
class Doctor(Base, TimestampMixin):
    __tablename__ = "doctors"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), unique=True, index=True)
    alias_id: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(180), nullable=False)
    primary_phone: Mapped[str] = mapped_column(String(32), nullable=False)
    secondary_phone: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    qualifications: Mapped[str] = mapped_column(String(255), nullable=False)
    specialty: Mapped[str] = mapped_column(String(140), nullable=False, index=True)
    medical_registration_id: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    hpr_id: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)  # ABDM Healthcare Professionals Registry
    verification_status: Mapped[str] = mapped_column(
        String(30), default="pending", nullable=False
    )  # pending | verified | rejected
    presence_status: Mapped[str] = mapped_column(
        String(30), default="Off Duty", nullable=False
    )  # On Duty | In Surgery | Break | Off Duty
    chamber_timings: Mapped[str] = mapped_column(String(200), default="Mon–Sat 09:00–14:00")
    consultation_fee: Mapped[float] = mapped_column(Float, default=800.0)


class DoctorCredential(Base, TimestampMixin):
    __tablename__ = "doctor_credentials"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    doctor_id: Mapped[str] = mapped_column(String(36), ForeignKey("doctors.id", ondelete="CASCADE"), index=True)
    credential_type: Mapped[str] = mapped_column(String(60), nullable=False)  # degree | license | council_cert
    issuing_body: Mapped[str] = mapped_column(String(160), nullable=False)
    reference_number: Mapped[str] = mapped_column(String(100), nullable=False)
    verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    verified_by_user_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("users.id", ondelete="SET NULL"))
    status: Mapped[str] = mapped_column(String(30), default="pending", nullable=False)


class DoctorHospitalAffiliation(Base, TimestampMixin):
    __tablename__ = "doctor_hospital_affiliations"
    __table_args__ = (UniqueConstraint("doctor_id", "hospital_id", name="uq_doc_hospital"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    doctor_id: Mapped[str] = mapped_column(String(36), ForeignKey("doctors.id", ondelete="CASCADE"), index=True)
    hospital_id: Mapped[str] = mapped_column(String(36), ForeignKey("hospitals.id", ondelete="CASCADE"), index=True)
    department_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("departments.id", ondelete="SET NULL"))
    chamber_timings: Mapped[str] = mapped_column(String(200), default="Mon–Fri 10:00–13:00")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class DoctorPresenceLog(Base):
    __tablename__ = "doctor_presence_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    doctor_id: Mapped[str] = mapped_column(String(36), ForeignKey("doctors.id", ondelete="CASCADE"), index=True)
    hospital_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("hospitals.id", ondelete="SET NULL"), index=True)
    status: Mapped[str] = mapped_column(String(30), nullable=False)
    method: Mapped[str] = mapped_column(String(30), default="alias_id")  # alias_id | qr_scan | manual
    note: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)


# ---------------------------------------------------------------------------
# 4. Patients & Profiles
# ---------------------------------------------------------------------------
class Patient(Base, TimestampMixin):
    __tablename__ = "patients"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), unique=True, index=True)
    medth_uid: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    abha_address: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)  # Future ABDM link
    full_name: Mapped[str] = mapped_column(String(180), nullable=False)
    phone: Mapped[str] = mapped_column(String(32), nullable=False)
    date_of_birth: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    age: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    sex: Mapped[Optional[str]] = mapped_column(String(24), nullable=True)
    address: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    blood_group: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)
    emergency_contact_name: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    emergency_contact_phone: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)


class PatientProfile(Base, TimestampMixin):
    """Minimal extended patient metadata (data-minimisation compliant)."""
    __tablename__ = "patient_profiles"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    patient_id: Mapped[str] = mapped_column(String(36), ForeignKey("patients.id", ondelete="CASCADE"), unique=True)
    allergies_summary: Mapped[str] = mapped_column(Text, default="None reported")
    chronic_conditions_summary: Mapped[str] = mapped_column(Text, default="None reported")
    preferred_pharmacy_area: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    preventive_care_notes: Mapped[str] = mapped_column(Text, default="")
    vaccination_status_summary: Mapped[str] = mapped_column(Text, default="Up to date")


class HospitalPatientDirectory(Base, TimestampMixin):
    """Tracks active vs archived patient operational relationship per hospital tenant."""
    __tablename__ = "hospital_patient_directory"
    __table_args__ = (UniqueConstraint("hospital_id", "patient_id", name="uq_hosp_patient_dir"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    hospital_id: Mapped[str] = mapped_column(String(36), ForeignKey("hospitals.id", ondelete="CASCADE"), index=True)
    patient_id: Mapped[str] = mapped_column(String(36), ForeignKey("patients.id", ondelete="CASCADE"), index=True)
    directory_status: Mapped[str] = mapped_column(
        String(30), default="active", nullable=False
    )  # active | referred_archived | cancelled_archived
    archival_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    archived_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    retention_until_year: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)


# ---------------------------------------------------------------------------
# 5. Central Patient Health Vault & Document Versions
# ---------------------------------------------------------------------------
class PatientVaultDocument(Base, TimestampMixin):
    __tablename__ = "patient_vault_documents"
    __table_args__ = (Index("ix_vault_patient_cat", "patient_id", "category"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    patient_id: Mapped[str] = mapped_column(String(36), ForeignKey("patients.id", ondelete="CASCADE"), index=True)
    originating_hospital_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("hospitals.id", ondelete="SET NULL"), nullable=True, index=True
    )
    uploaded_by_user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="SET NULL"))
    title: Mapped[str] = mapped_column(String(220), nullable=False)
    category: Mapped[str] = mapped_column(
        String(50), nullable=False
    )  # lab_report | blood_report | mri | ct_scan | xray | ultrasound | prescription | vaccination | clinical_doc
    modality: Mapped[str] = mapped_column(String(40), default="PDF")  # PDF | IMAGE | DICOM | LAB
    facility_name: Mapped[str] = mapped_column(String(180), default="Self Uploaded")
    document_date: Mapped[str] = mapped_column(String(32), nullable=False)
    document_status: Mapped[str] = mapped_column(String(30), default="verified")  # synced | uploaded | verified | archived
    is_immutable: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    current_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    storage_key: Mapped[str] = mapped_column(String(500), nullable=False)
    storage_backend: Mapped[str] = mapped_column(String(32), default="local_encrypted")
    content_type: Mapped[str] = mapped_column(String(120), default="application/pdf")
    size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    checksum_sha256: Mapped[str] = mapped_column(String(64), default="")
    dicom_viewer_ref: Mapped[Optional[str]] = mapped_column(String(300), nullable=True)  # Future OHIF URL/StudyUID
    abdm_care_context_ref: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)


class DocumentVersion(Base):
    __tablename__ = "document_versions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    document_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("patient_vault_documents.id", ondelete="CASCADE"), index=True
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    storage_key: Mapped[str] = mapped_column(String(500), nullable=False)
    checksum_sha256: Mapped[str] = mapped_column(String(64), default="")
    note: Mapped[str] = mapped_column(String(255), default="Initial immutable upload")
    uploaded_by_user_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)


# ---------------------------------------------------------------------------
# 6. Consent Ledger & Append-Only Access Events
# ---------------------------------------------------------------------------
class ConsentRecord(Base, TimestampMixin):
    __tablename__ = "consent_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    patient_id: Mapped[str] = mapped_column(String(36), ForeignKey("patients.id", ondelete="CASCADE"), index=True)
    grantee_hospital_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=True, index=True
    )
    grantee_doctor_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("doctors.id", ondelete="CASCADE"), nullable=True, index=True
    )
    grantee_pharmacy_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("pharmacies.id", ondelete="CASCADE"), nullable=True, index=True
    )
    document_ids_json: Mapped[str] = mapped_column(Text, default="[]")  # JSON array of vault doc IDs (empty = none unless scope=all_selected)
    scope: Mapped[str] = mapped_column(String(40), default="selected_documents")  # selected_documents | pharmacy_rx | referral_bundle
    purpose: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="active", nullable=False, index=True)  # active | revoked | expired
    granted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    revocation_reason: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)


class ConsentAccessEvent(Base):
    __tablename__ = "consent_access_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    consent_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("consent_records.id", ondelete="SET NULL"), nullable=True, index=True
    )
    patient_id: Mapped[str] = mapped_column(String(36), ForeignKey("patients.id", ondelete="CASCADE"), index=True)
    document_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("patient_vault_documents.id", ondelete="SET NULL"), nullable=True
    )
    accessor_user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="SET NULL"))
    accessor_role: Mapped[str] = mapped_column(String(40), nullable=False)
    hospital_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    action: Mapped[str] = mapped_column(String(60), nullable=False)  # view | download | denied_no_consent | grant | revoke
    reason: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)


# ---------------------------------------------------------------------------
# 7. Appointments, Consultations, Prescriptions & Versions
# ---------------------------------------------------------------------------
class Appointment(Base, TimestampMixin):
    __tablename__ = "appointments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    hospital_id: Mapped[str] = mapped_column(String(36), ForeignKey("hospitals.id", ondelete="CASCADE"), index=True)
    department_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("departments.id", ondelete="SET NULL"))
    doctor_id: Mapped[str] = mapped_column(String(36), ForeignKey("doctors.id", ondelete="CASCADE"), index=True)
    patient_id: Mapped[str] = mapped_column(String(36), ForeignKey("patients.id", ondelete="CASCADE"), index=True)
    appointment_date: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    slot_time: Mapped[str] = mapped_column(String(20), nullable=False)
    appointment_type: Mapped[str] = mapped_column(String(30), default="offline")  # online | offline | follow_up
    status: Mapped[str] = mapped_column(
        String(30), default="Scheduled", nullable=False, index=True
    )  # Scheduled | Confirmed | Completed | Cancelled | No Show
    reason: Mapped[str] = mapped_column(String(255), default="")
    consultation_fee: Mapped[float] = mapped_column(Float, default=800.0)
    payment_status: Mapped[str] = mapped_column(String(30), default="Pending")  # Paid | Unpaid | Pending | Refund Initiated | Refunded
    video_room_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)


class Consultation(Base, TimestampMixin):
    __tablename__ = "consultations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    appointment_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("appointments.id", ondelete="SET NULL"), nullable=True, index=True
    )
    hospital_id: Mapped[str] = mapped_column(String(36), ForeignKey("hospitals.id", ondelete="CASCADE"), index=True)
    doctor_id: Mapped[str] = mapped_column(String(36), ForeignKey("doctors.id", ondelete="CASCADE"), index=True)
    patient_id: Mapped[str] = mapped_column(String(36), ForeignKey("patients.id", ondelete="CASCADE"), index=True)
    mode: Mapped[str] = mapped_column(String(20), default="in_person")  # in_person | text | video_demo
    chief_complaint: Mapped[str] = mapped_column(Text, default="")
    clinical_notes: Mapped[str] = mapped_column(Text, default="")
    follow_up_notes: Mapped[str] = mapped_column(Text, default="")
    next_follow_up_date: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    routing_destination: Mapped[str] = mapped_column(String(30), default="checkup")  # checkup | operation | discharged
    chat_messages_json: Mapped[str] = mapped_column(Text, default="[]")


class Prescription(Base, TimestampMixin):
    __tablename__ = "prescriptions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    hospital_id: Mapped[str] = mapped_column(String(36), ForeignKey("hospitals.id", ondelete="CASCADE"), index=True)
    doctor_id: Mapped[str] = mapped_column(String(36), ForeignKey("doctors.id", ondelete="CASCADE"), index=True)
    patient_id: Mapped[str] = mapped_column(String(36), ForeignKey("patients.id", ondelete="CASCADE"), index=True)
    consultation_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("consultations.id", ondelete="SET NULL"), nullable=True
    )
    rx_reference: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    diagnosis_summary: Mapped[str] = mapped_column(String(255), default="")
    instructions: Mapped[str] = mapped_column(Text, default="")
    current_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    routed_to: Mapped[str] = mapped_column(String(30), default="checkup")  # checkup | operations
    vault_document_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("patient_vault_documents.id", ondelete="SET NULL"), nullable=True
    )
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)


class PrescriptionVersion(Base):
    __tablename__ = "prescription_versions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    prescription_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("prescriptions.id", ondelete="CASCADE"), index=True
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    items_json: Mapped[str] = mapped_column(Text, default="[]")
    instructions: Mapped[str] = mapped_column(Text, default="")
    photo_storage_key: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    change_note: Mapped[str] = mapped_column(String(255), default="Initial prescription")
    created_by_user_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)


# ---------------------------------------------------------------------------
# 8. Operations & Follow-Up Records
# ---------------------------------------------------------------------------
class OperationRecord(Base, TimestampMixin):
    __tablename__ = "operations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    hospital_id: Mapped[str] = mapped_column(String(36), ForeignKey("hospitals.id", ondelete="CASCADE"), index=True)
    doctor_id: Mapped[str] = mapped_column(String(36), ForeignKey("doctors.id", ondelete="CASCADE"), index=True)
    patient_id: Mapped[str] = mapped_column(String(36), ForeignKey("patients.id", ondelete="CASCADE"), index=True)
    prescription_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("prescriptions.id", ondelete="SET NULL"), nullable=True
    )
    procedure_name: Mapped[str] = mapped_column(String(220), nullable=False)
    operation_date: Mapped[str] = mapped_column(String(20), nullable=False)
    discharge_date: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    status: Mapped[str] = mapped_column(
        String(40), default="Active", nullable=False
    )  # Active | Completed Successfully | Cancelled
    ot_room: Mapped[str] = mapped_column(String(40), default="OT-02")
    notes: Mapped[str] = mapped_column(Text, default="")


class FollowUpRecord(Base, TimestampMixin):
    __tablename__ = "follow_up_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    hospital_id: Mapped[str] = mapped_column(String(36), ForeignKey("hospitals.id", ondelete="CASCADE"), index=True)
    doctor_id: Mapped[str] = mapped_column(String(36), ForeignKey("doctors.id", ondelete="CASCADE"), index=True)
    patient_id: Mapped[str] = mapped_column(String(36), ForeignKey("patients.id", ondelete="CASCADE"), index=True)
    operation_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("operations.id", ondelete="SET NULL"), nullable=True
    )
    scheduled_date: Mapped[str] = mapped_column(String(20), nullable=False)
    milestone_title: Mapped[str] = mapped_column(String(180), nullable=False)
    status: Mapped[str] = mapped_column(
        String(30), default="upcoming", nullable=False
    )  # upcoming | completed | missed | rescheduled
    reschedule_window_days: Mapped[int] = mapped_column(Integer, default=7, nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="")


# ---------------------------------------------------------------------------
# 9. Diagnostics: Orders, Reports, Immutable Annotations, Vitals
# ---------------------------------------------------------------------------
DIAGNOSTIC_ORDER_STAGES = [
    "Ordered",
    "Scheduled",
    "Sample Collected",
    "Processing",
    "Report Uploaded",
    "Doctor Reviewed",
    "Closed",
]


class DiagnosticOrder(Base, TimestampMixin):
    __tablename__ = "diagnostic_orders"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    hospital_id: Mapped[str] = mapped_column(String(36), ForeignKey("hospitals.id", ondelete="CASCADE"), index=True)
    doctor_id: Mapped[str] = mapped_column(String(36), ForeignKey("doctors.id", ondelete="CASCADE"), index=True)
    patient_id: Mapped[str] = mapped_column(String(36), ForeignKey("patients.id", ondelete="CASCADE"), index=True)
    test_title: Mapped[str] = mapped_column(String(200), nullable=False)
    modality: Mapped[str] = mapped_column(String(50), nullable=False)  # MRI | CT | X-Ray | Ultrasound | Blood | Lab
    priority: Mapped[str] = mapped_column(String(20), default="routine")  # routine | urgent | stat
    status: Mapped[str] = mapped_column(String(40), default="Ordered", nullable=False)
    stage_history_json: Mapped[str] = mapped_column(Text, default="[]")
    notes: Mapped[str] = mapped_column(Text, default="")


class DiagnosticReport(Base, TimestampMixin):
    __tablename__ = "diagnostic_reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    order_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("diagnostic_orders.id", ondelete="SET NULL"), nullable=True
    )
    vault_document_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("patient_vault_documents.id", ondelete="CASCADE"), index=True
    )
    hospital_id: Mapped[str] = mapped_column(String(36), ForeignKey("hospitals.id", ondelete="CASCADE"), index=True)
    patient_id: Mapped[str] = mapped_column(String(36), ForeignKey("patients.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    modality: Mapped[str] = mapped_column(String(50), nullable=False)
    report_date: Mapped[str] = mapped_column(String(20), nullable=False)
    facility_name: Mapped[str] = mapped_column(String(180), nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="Report Uploaded")  # Report Uploaded | Doctor Reviewed | Closed
    is_red_flagged: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class ClinicalAnnotation(Base, TimestampMixin):
    """Separate from original immutable files (append/versioned clinical overlays)."""
    __tablename__ = "clinical_annotations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    report_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("diagnostic_reports.id", ondelete="CASCADE"), index=True
    )
    doctor_id: Mapped[str] = mapped_column(String(36), ForeignKey("doctors.id", ondelete="CASCADE"))
    observation: Mapped[str] = mapped_column(Text, nullable=False)
    red_flag: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    reviewed_status: Mapped[str] = mapped_column(String(40), default="Reviewed")
    version_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)


class PatientVital(Base):
    __tablename__ = "patient_vitals"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    patient_id: Mapped[str] = mapped_column(String(36), ForeignKey("patients.id", ondelete="CASCADE"), index=True)
    recorded_date: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    systolic_bp: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    diastolic_bp: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    blood_glucose_mg_dl: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    heart_rate_bpm: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    sleep_hours: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    activity_steps: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    source: Mapped[str] = mapped_column(String(40), default="patient_entry")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)


# ---------------------------------------------------------------------------
# 10. Medications, Schedules, Adherence Logs
# ---------------------------------------------------------------------------
class Medication(Base, TimestampMixin):
    __tablename__ = "medications"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    patient_id: Mapped[str] = mapped_column(String(36), ForeignKey("patients.id", ondelete="CASCADE"), index=True)
    prescription_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("prescriptions.id", ondelete="SET NULL"), nullable=True
    )
    prescribing_doctor_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("doctors.id", ondelete="SET NULL"), nullable=True
    )
    medicine_name: Mapped[str] = mapped_column(String(180), nullable=False)
    dosage: Mapped[str] = mapped_column(String(80), nullable=False)
    frequency: Mapped[str] = mapped_column(String(100), nullable=False)  # e.g., Twice daily (08:00, 20:00)
    duration_days: Mapped[int] = mapped_column(Integer, default=14)
    prescription_ref: Mapped[str] = mapped_column(String(60), default="")
    received_status: Mapped[str] = mapped_column(
        String(30), default="received", nullable=False
    )  # pending_purchase | received
    prescribed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)
    received_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class MedicationSchedule(Base):
    __tablename__ = "medication_schedules"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    medication_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("medications.id", ondelete="CASCADE"), index=True
    )
    scheduled_time: Mapped[str] = mapped_column(String(16), nullable=False)  # HH:MM
    meal_relation: Mapped[str] = mapped_column(String(40), default="After meal")
    reminder_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class MedicationAdherenceLog(Base):
    __tablename__ = "medication_adherence_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    medication_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("medications.id", ondelete="CASCADE"), index=True
    )
    patient_id: Mapped[str] = mapped_column(String(36), ForeignKey("patients.id", ondelete="CASCADE"), index=True)
    scheduled_for: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False)  # Taken | Missed | Skipped
    note: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)


# ---------------------------------------------------------------------------
# 11. Pharmacies, Inventory, Privacy-Preserving Stock Enquiries, Orders
# ---------------------------------------------------------------------------
class Pharmacy(Base, TimestampMixin):
    __tablename__ = "pharmacies"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    license_number: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    area: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    address: Mapped[str] = mapped_column(Text, nullable=False)
    contact_number: Mapped[str] = mapped_column(String(40), nullable=False)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    supports_cod: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class PharmacyInventory(Base, TimestampMixin):
    __tablename__ = "pharmacy_inventory"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    pharmacy_id: Mapped[str] = mapped_column(String(36), ForeignKey("pharmacies.id", ondelete="CASCADE"), index=True)
    medicine_name: Mapped[str] = mapped_column(String(180), nullable=False, index=True)
    brand_name: Mapped[str] = mapped_column(String(140), nullable=False)
    generic_name: Mapped[str] = mapped_column(String(180), nullable=False)
    strength: Mapped[str] = mapped_column(String(60), nullable=False)
    category: Mapped[str] = mapped_column(String(80), default="General")
    unit_price: Mapped[float] = mapped_column(Float, nullable=False)
    stock_quantity: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_available: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    requires_prescription: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class StockEnquiry(Base, TimestampMixin):
    """Privacy-preserving limited stock ping: NEVER includes full medical history."""
    __tablename__ = "stock_enquiries"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    patient_id: Mapped[str] = mapped_column(String(36), ForeignKey("patients.id", ondelete="CASCADE"), index=True)
    pharmacy_id: Mapped[str] = mapped_column(String(36), ForeignKey("pharmacies.id", ondelete="CASCADE"), index=True)
    requested_items_json: Mapped[str] = mapped_column(Text, default="[]")  # ONLY medicine names & qty
    area_filter: Mapped[str] = mapped_column(String(120), default="")
    status: Mapped[str] = mapped_column(String(30), default="pending")  # pending | responded | selected | expired
    quoted_total: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    availability_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    responded_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class PharmacyOrder(Base, TimestampMixin):
    __tablename__ = "pharmacy_orders"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    order_number: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    patient_id: Mapped[str] = mapped_column(String(36), ForeignKey("patients.id", ondelete="CASCADE"), index=True)
    pharmacy_id: Mapped[str] = mapped_column(String(36), ForeignKey("pharmacies.id", ondelete="CASCADE"), index=True)
    prescription_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("prescriptions.id", ondelete="SET NULL"), nullable=True
    )
    items_json: Mapped[str] = mapped_column(Text, default="[]")
    total_amount: Mapped[float] = mapped_column(Float, nullable=False)
    payment_method: Mapped[str] = mapped_column(String(20), default="ONLINE")  # ONLINE | COD
    payment_status: Mapped[str] = mapped_column(String(30), default="Pending")
    requires_rx_verification: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    rx_verified_status: Mapped[str] = mapped_column(
        String(30), default="not_required"
    )  # not_required | pending | verified | rejected
    rx_verified_by_user_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("users.id", ondelete="SET NULL"))
    order_status: Mapped[str] = mapped_column(
        String(30), default="Confirmed"
    )  # Confirmed | Processing | Dispatched | Delivered | Cancelled
    delivery_address: Mapped[str] = mapped_column(Text, default="")
    received_confirmed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


# ---------------------------------------------------------------------------
# 12. Payments, Notifications, Referrals, Audit Logs, Retention Policies
# ---------------------------------------------------------------------------
class Payment(Base, TimestampMixin):
    __tablename__ = "payments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    reference_type: Mapped[str] = mapped_column(String(40), nullable=False)  # appointment | pharmacy_order | procedure
    reference_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    hospital_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("hospitals.id", ondelete="SET NULL"), index=True)
    pharmacy_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("pharmacies.id", ondelete="SET NULL"), index=True)
    patient_id: Mapped[str] = mapped_column(String(36), ForeignKey("patients.id", ondelete="CASCADE"), index=True)
    amount: Mapped[float] = mapped_column(Float, nullable=False)
    currency: Mapped[str] = mapped_column(String(8), default="INR")
    method: Mapped[str] = mapped_column(String(30), default="ONLINE")
    status: Mapped[str] = mapped_column(
        String(30), default="Pending", nullable=False
    )  # Paid | Unpaid | Pending | Refund Initiated | Refunded
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    provider: Mapped[str] = mapped_column(String(40), default="mock_escrow")
    description: Mapped[str] = mapped_column(String(255), default="")
    receipt_number: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)


class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True)
    category: Mapped[str] = mapped_column(String(40), nullable=False)
    # appointment | prescription | diagnostic | referral | pharmacy | medication | follow_up | system
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    channel: Mapped[str] = mapped_column(String(20), default="in_app")  # in_app | sms_sim | email_sim | push_sim
    is_simulated_delivery: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    action_route: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False)


class Referral(Base, TimestampMixin):
    __tablename__ = "referrals"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    patient_id: Mapped[str] = mapped_column(String(36), ForeignKey("patients.id", ondelete="CASCADE"), index=True)
    referring_hospital_id: Mapped[str] = mapped_column(String(36), ForeignKey("hospitals.id", ondelete="CASCADE"), index=True)
    receiving_hospital_id: Mapped[str] = mapped_column(String(36), ForeignKey("hospitals.id", ondelete="CASCADE"), index=True)
    referring_doctor_id: Mapped[str] = mapped_column(String(36), ForeignKey("doctors.id", ondelete="CASCADE"))
    receiving_doctor_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("doctors.id", ondelete="SET NULL"), nullable=True
    )
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    selected_document_ids_json: Mapped[str] = mapped_column(Text, default="[]")
    status: Mapped[str] = mapped_column(
        String(40), default="Pending Patient Consent", nullable=False
    )  # Pending Patient Consent | Authorized & Shared | Reviewed by Receiving Hospital | Completed | Declined
    consent_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("consent_records.id", ondelete="SET NULL"), nullable=True
    )
    receiving_review_note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    hospital_a_archived: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    referral_date: Mapped[str] = mapped_column(String(20), nullable=False)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    action: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    entity_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    actor_user_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True, index=True)
    actor_role: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    hospital_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True, index=True)
    ip_address: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    outcome: Mapped[str] = mapped_column(String(20), default="success")
    metadata_json: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, nullable=False, index=True)


class RecordRetentionPolicy(Base, TimestampMixin):
    __tablename__ = "record_retention_policies"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    record_category: Mapped[str] = mapped_column(String(60), unique=True, nullable=False)
    retention_years: Mapped[int] = mapped_column(Integer, nullable=False)
    archive_mode: Mapped[str] = mapped_column(String(40), default="restricted_archive")
    legal_basis: Mapped[str] = mapped_column(String(255), nullable=False)
    auto_revoke_central_vault_access: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
