"""Authentication router: login, refresh rotation, logout, OTP, doctor/patient registration, passkey-ready metadata."""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.audit import log_audit
from app.core.deps import AuthContext, get_current_auth
from app.core.security import (
    create_access_token,
    create_refresh_token,
    generate_alias_id,
    generate_otp,
    hash_password,
    hash_token,
    utcnow,
    verify_password,
)
from app.db.session import get_db
from app.models.entities import (
    Doctor,
    DoctorHospitalAffiliation,
    Hospital,
    OTPChallenge,
    Patient,
    PatientProfile,
    User,
    UserSession,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


class LoginRequest(BaseModel):
    identifier: str = Field(..., description="Username, email, or phone number")
    password: str
    portal_type: Optional[str] = None  # hospital | doctor | patient | pharmacy | admin


class RefreshRequest(BaseModel):
    refresh_token: str


class OTPRequestPayload(BaseModel):
    target: str
    purpose: str = "login"  # login | recovery | step_up


class OTPVerifyPayload(BaseModel):
    target: str
    code: str
    purpose: str = "login"
    new_password: Optional[str] = None


class PatientRegisterRequest(BaseModel):
    full_name: str
    phone: str
    username: str
    password: str = Field(..., min_length=6)
    email: Optional[str] = None
    date_of_birth: Optional[str] = None
    age: Optional[int] = None
    sex: Optional[str] = None
    address: Optional[str] = None
    emergency_contact_name: Optional[str] = None
    emergency_contact_phone: Optional[str] = None
    preferred_language: str = "en"


class DoctorRegisterRequest(BaseModel):
    full_name: str
    username: str
    password: str = Field(..., min_length=6)
    primary_phone: str
    secondary_phone: Optional[str] = None
    email: Optional[str] = None
    qualifications: str
    specialty: str
    medical_registration_id: str
    associated_hospital_ids: list[str] = Field(default_factory=list)
    chamber_timings: str = "Mon–Sat 09:00–13:00"
    preferred_language: str = "en"


def _issue_session_tokens(db: Session, user: User, request: Request, step_up: bool = False) -> dict:
    sid = str(uuid.uuid4())
    raw_refresh, refresh_hash, expires_at = create_refresh_token(user.id, sid)
    sess = UserSession(
        id=sid,
        user_id=user.id,
        refresh_token_hash=refresh_hash,
        expires_at=expires_at,
        ip_address=request.client.host if request.client else None,
        user_agent=(request.headers.get("user-agent") or "")[:250],
        step_up_verified=step_up,
    )
    db.add(sess)
    user.last_login_at = utcnow()
    access = create_access_token(
        subject=user.id,
        role=user.role_name,
        hospital_id=user.hospital_id,
        pharmacy_id=user.pharmacy_id,
        session_id=sid,
        step_up_verified=step_up,
    )
    profile = {
        "id": user.id,
        "username": user.username,
        "full_name": user.full_name,
        "email": user.email,
        "phone": user.phone,
        "role": user.role_name,
        "preferred_language": user.preferred_language,
        "hospital_id": user.hospital_id,
        "pharmacy_id": user.pharmacy_id,
        "is_verified": user.is_verified,
        "webauthn_enabled": user.webauthn_enabled,
    }
    if user.role_name == "doctor":
        doc = db.query(Doctor).filter(Doctor.user_id == user.id).first()
        if doc:
            profile["doctor_id"] = doc.id
            profile["alias_id"] = doc.alias_id
            profile["presence_status"] = doc.presence_status
            profile["verification_status"] = doc.verification_status
    elif user.role_name == "patient":
        pat = db.query(Patient).filter(Patient.user_id == user.id).first()
        if pat:
            profile["patient_id"] = pat.id
            profile["medth_uid"] = pat.medth_uid
    return {
        "access_token": access,
        "refresh_token": raw_refresh,
        "token_type": "bearer",
        "step_up_verified": step_up,
        "user": profile,
    }


def _find_user_by_identifier(db: Session, identifier: str) -> Optional[User]:
    val = identifier.strip()
    return (
        db.query(User)
        .filter((User.username == val) | (User.email == val) | (User.phone == val))
        .first()
    )


@router.post("/login")
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    user = _find_user_by_identifier(db, payload.identifier)
    if not user or not verify_password(payload.password, user.password_hash):
        log_audit(
            db,
            action="auth.login_failed",
            entity_type="user",
            actor_user_id=user.id if user else None,
            ip_address=request.client.host if request.client else None,
            outcome="failure",
            metadata={"identifier": payload.identifier, "portal_type": payload.portal_type},
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username/phone or password",
        )
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account deactivated")

    # Enforce portal-role matching when specified
    portal_roles = {
        "hospital": {"hospital_admin", "hospital_staff"},
        "doctor": {"doctor"},
        "patient": {"patient"},
        "pharmacy": {"pharmacist"},
        "admin": {"platform_admin", "developer_ops"},
    }
    if payload.portal_type and payload.portal_type in portal_roles:
        if user.role_name not in portal_roles[payload.portal_type]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"This account belongs to the '{user.role_name}' portal, not '{payload.portal_type}'",
            )

    tokens = _issue_session_tokens(db, user, request)
    log_audit(
        db,
        action="auth.login_success",
        entity_type="user",
        entity_id=user.id,
        actor_user_id=user.id,
        actor_role=user.role_name,
        hospital_id=user.hospital_id,
        ip_address=request.client.host if request.client else None,
        metadata={"portal_type": payload.portal_type},
    )
    db.commit()
    return tokens


@router.post("/refresh")
def refresh_tokens(payload: RefreshRequest, request: Request, db: Session = Depends(get_db)):
    hashed = hash_token(payload.refresh_token)
    old = db.query(UserSession).filter(UserSession.refresh_token_hash == hashed).first()
    if not old or old.revoked_at is not None:
        raise HTTPException(status_code=401, detail="Invalid or revoked refresh token")
    exp = old.expires_at if old.expires_at.tzinfo else old.expires_at.replace(tzinfo=timezone.utc)
    if exp < utcnow():
        raise HTTPException(status_code=401, detail="Refresh token expired")
    user = db.query(User).filter(User.id == old.user_id, User.is_active == True).first()  # noqa: E712
    if not user:
        raise HTTPException(status_code=401, detail="User unavailable")

    # Rotate refresh token
    new_bundle = _issue_session_tokens(db, user, request, step_up=old.step_up_verified)
    old.revoked_at = utcnow()
    db.commit()
    return new_bundle


@router.post("/logout")
def logout(auth: AuthContext = Depends(get_current_auth), db: Session = Depends(get_db)):
    if auth.session_id:
        sess = db.query(UserSession).filter(UserSession.id == auth.session_id).first()
        if sess:
            sess.revoked_at = utcnow()
    log_audit(
        db,
        action="auth.logout",
        entity_type="user",
        entity_id=auth.user.id,
        actor_user_id=auth.user.id,
        actor_role=auth.role,
        hospital_id=auth.hospital_id,
    )
    db.commit()
    return {"status": "logged_out"}


@router.get("/me")
def get_me(auth: AuthContext = Depends(get_current_auth), db: Session = Depends(get_db)):
    u = auth.user
    data = {
        "id": u.id,
        "username": u.username,
        "full_name": u.full_name,
        "email": u.email,
        "phone": u.phone,
        "role": u.role_name,
        "preferred_language": u.preferred_language,
        "hospital_id": u.hospital_id,
        "pharmacy_id": u.pharmacy_id,
        "is_verified": u.is_verified,
        "webauthn_enabled": u.webauthn_enabled,
        "step_up_verified": auth.step_up_verified,
        "doctor_id": auth.doctor_id,
        "patient_id": auth.patient_id,
        "last_login_at": u.last_login_at.isoformat() if u.last_login_at else None,
    }
    if auth.hospital_id:
        hosp = db.query(Hospital).filter(Hospital.id == auth.hospital_id).first()
        data["hospital_name"] = hosp.name if hosp else None
    if auth.doctor_id:
        doc = db.query(Doctor).filter(Doctor.id == auth.doctor_id).first()
        if doc:
            data["alias_id"] = doc.alias_id
            data["presence_status"] = doc.presence_status
            data["verification_status"] = doc.verification_status
    if auth.patient_id:
        pat = db.query(Patient).filter(Patient.id == auth.patient_id).first()
        if pat:
            data["medth_uid"] = pat.medth_uid
    return data


@router.patch("/language")
def update_language(body: dict, auth: AuthContext = Depends(get_current_auth), db: Session = Depends(get_db)):
    lang = body.get("language", "en")
    if lang not in ("en", "hi", "bn"):
        raise HTTPException(status_code=400, detail="Unsupported language. Choose en, hi, or bn.")
    auth.user.preferred_language = lang
    db.commit()
    return {"preferred_language": lang}


@router.post("/otp/request")
def request_otp(payload: OTPRequestPayload, db: Session = Depends(get_db)):
    user = _find_user_by_identifier(db, payload.target)
    code = generate_otp()
    challenge = OTPChallenge(
        target=payload.target.strip(),
        purpose=payload.purpose,
        code_hash=hash_token(code),
        expires_at=utcnow() + timedelta(minutes=10),
    )
    db.add(challenge)
    db.commit()
    # Clearly labelled simulated OTP for MVP/demo (no live SMS provider configured)
    return {
        "status": "otp_sent_simulated",
        "target_found": bool(user),
        "expires_in_seconds": 600,
        "demo_otp": code,
        "note": "Simulated OTP (MVP). Configure SMS/Email adapter for live delivery.",
    }


@router.post("/otp/verify")
def verify_otp(payload: OTPVerifyPayload, request: Request, db: Session = Depends(get_db)):
    challenge = (
        db.query(OTPChallenge)
        .filter(
            OTPChallenge.target == payload.target.strip(),
            OTPChallenge.purpose == payload.purpose,
            OTPChallenge.consumed_at.is_(None),
        )
        .order_by(OTPChallenge.created_at.desc())
        .first()
    )
    if not challenge:
        raise HTTPException(status_code=400, detail="No active OTP challenge found")
    exp = challenge.expires_at if challenge.expires_at.tzinfo else challenge.expires_at.replace(tzinfo=timezone.utc)
    if exp < utcnow():
        raise HTTPException(status_code=400, detail="OTP expired")
    challenge.attempts += 1
    if challenge.code_hash != hash_token(payload.code.strip()):
        db.commit()
        raise HTTPException(status_code=400, detail="Invalid OTP code")

    challenge.consumed_at = utcnow()
    user = _find_user_by_identifier(db, payload.target)
    if not user:
        db.commit()
        raise HTTPException(status_code=404, detail="Account not found for target")

    if payload.purpose == "recovery":
        if not payload.new_password or len(payload.new_password) < 6:
            db.commit()
            raise HTTPException(status_code=400, detail="New password must be at least 6 characters")
        user.password_hash = hash_password(payload.new_password)
        log_audit(db, action="auth.password_recovered", entity_type="user", entity_id=user.id, actor_user_id=user.id)
        db.commit()
        return {"status": "password_updated"}

    tokens = _issue_session_tokens(db, user, request, step_up=True)
    log_audit(
        db,
        action=f"auth.otp_{payload.purpose}_verified",
        entity_type="user",
        entity_id=user.id,
        actor_user_id=user.id,
        actor_role=user.role_name,
    )
    db.commit()
    return tokens


@router.get("/webauthn/options")
def webauthn_options(auth: AuthContext = Depends(get_current_auth)):
    """Passkey/WebAuthn-ready registration/assertion options stub."""
    return {
        "rp": {"name": "MEDth Healthcare Ecosystem", "id": "localhost"},
        "user": {"id": auth.user.id, "name": auth.user.username, "displayName": auth.user.full_name},
        "challenge_ready": True,
        "status": "passkey_ready_architecture",
        "note": "No facial recognition templates are stored. Passkeys/hardware keys use WebAuthn public-key credentials.",
    }


@router.post("/register/patient", status_code=201)
def register_patient(payload: PatientRegisterRequest, request: Request, db: Session = Depends(get_db)):
    if _find_user_by_identifier(db, payload.username) or _find_user_by_identifier(db, payload.phone):
        raise HTTPException(status_code=409, detail="Username or phone already registered")

    user = User(
        username=payload.username.strip(),
        email=payload.email.strip() if payload.email else None,
        phone=payload.phone.strip(),
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        role_name="patient",
        preferred_language=payload.preferred_language if payload.preferred_language in ("en", "hi", "bn") else "en",
        is_verified=True,
    )
    db.add(user)
    db.flush()

    pat = Patient(
        user_id=user.id,
        medth_uid=generate_alias_id("PT"),
        full_name=payload.full_name.strip(),
        phone=payload.phone.strip(),
        date_of_birth=payload.date_of_birth,
        age=payload.age,
        sex=payload.sex,
        address=payload.address,
        emergency_contact_name=payload.emergency_contact_name,
        emergency_contact_phone=payload.emergency_contact_phone,
    )
    db.add(pat)
    db.flush()
    db.add(PatientProfile(patient_id=pat.id))

    tokens = _issue_session_tokens(db, user, request)
    log_audit(db, action="patient.registered", entity_type="patient", entity_id=pat.id, actor_user_id=user.id, actor_role="patient")
    db.commit()
    return tokens


@router.post("/register/doctor", status_code=201)
def register_doctor(payload: DoctorRegisterRequest, db: Session = Depends(get_db)):
    if _find_user_by_identifier(db, payload.username) or _find_user_by_identifier(db, payload.primary_phone):
        raise HTTPException(status_code=409, detail="Username or primary phone already registered")
    if db.query(Doctor).filter(Doctor.medical_registration_id == payload.medical_registration_id.strip()).first():
        raise HTTPException(status_code=409, detail="Medical registration ID already exists")

    user = User(
        username=payload.username.strip(),
        email=payload.email.strip() if payload.email else None,
        phone=payload.primary_phone.strip(),
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        role_name="doctor",
        preferred_language=payload.preferred_language if payload.preferred_language in ("en", "hi", "bn") else "en",
        is_verified=False,  # Separate verification workflow
    )
    db.add(user)
    db.flush()

    doc = Doctor(
        user_id=user.id,
        alias_id=generate_alias_id("DR"),
        full_name=payload.full_name.strip(),
        primary_phone=payload.primary_phone.strip(),
        secondary_phone=payload.secondary_phone.strip() if payload.secondary_phone else None,
        qualifications=payload.qualifications.strip(),
        specialty=payload.specialty.strip(),
        medical_registration_id=payload.medical_registration_id.strip(),
        verification_status="pending",
        presence_status="Off Duty",
        chamber_timings=payload.chamber_timings,
    )
    db.add(doc)
    db.flush()

    for hid in payload.associated_hospital_ids:
        if db.query(Hospital).filter(Hospital.id == hid).first():
            db.add(
                DoctorHospitalAffiliation(
                    doctor_id=doc.id,
                    hospital_id=hid,
                    chamber_timings=payload.chamber_timings,
                )
            )

    log_audit(
        db,
        action="doctor.registered_pending_verification",
        entity_type="doctor",
        entity_id=doc.id,
        actor_user_id=user.id,
        actor_role="doctor",
        metadata={"registration_id": doc.medical_registration_id, "hospitals": payload.associated_hospital_ids},
    )
    db.commit()
    return {
        "status": "registration_successful",
        "message": "Registration Successful. Professional verification is a separate administrative process.",
        "doctor_id": doc.id,
        "alias_id": doc.alias_id,
        "verification_status": doc.verification_status,
        "username": user.username,
    }


@router.get("/sessions")
def list_login_activity(auth: AuthContext = Depends(get_current_auth), db: Session = Depends(get_db)):
    rows = (
        db.query(UserSession)
        .filter(UserSession.user_id == auth.user.id)
        .order_by(UserSession.created_at.desc())
        .limit(15)
        .all()
    )
    return [
        {
            "id": r.id,
            "created_at": r.created_at.isoformat(),
            "expires_at": r.expires_at.isoformat(),
            "revoked_at": r.revoked_at.isoformat() if r.revoked_at else None,
            "ip_address": r.ip_address,
            "user_agent": r.user_agent,
            "is_current": r.id == auth.session_id,
        }
        for r in rows
    ]
