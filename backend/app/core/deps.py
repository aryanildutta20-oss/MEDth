"""Authentication, RBAC, and PostgreSQL RLS tenant-binding dependencies."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.security import decode_access_token
from app.db.session import get_db, set_rls_context
from app.models.entities import Doctor, Hospital, Patient, Pharmacy, User

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass
class AuthContext:
    user: User
    role: str
    hospital_id: Optional[str]
    pharmacy_id: Optional[str]
    session_id: Optional[str]
    step_up_verified: bool
    ip_address: Optional[str]
    doctor_id: Optional[str] = None
    patient_id: Optional[str] = None


def get_current_auth(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> AuthContext:
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
        )
    payload = decode_access_token(credentials.credentials)
    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token subject",
        )
    user = db.query(User).filter(User.id == user_id, User.is_active == True).first()  # noqa: E712
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or deactivated",
        )

    role = user.role_name
    hospital_id = user.hospital_id
    pharmacy_id = user.pharmacy_id

    # Bind RLS variables on PostgreSQL per request transaction
    set_rls_context(db, user_id=user.id, role=role, hospital_id=hospital_id)

    doctor_id = None
    patient_id = None
    if role == "doctor":
        doc = db.query(Doctor).filter(Doctor.user_id == user.id).first()
        doctor_id = doc.id if doc else None
    elif role == "patient":
        pat = db.query(Patient).filter(Patient.user_id == user.id).first()
        patient_id = pat.id if pat else None

    return AuthContext(
        user=user,
        role=role,
        hospital_id=hospital_id,
        pharmacy_id=pharmacy_id,
        session_id=payload.get("sid"),
        step_up_verified=bool(payload.get("step_up")),
        ip_address=request.client.host if request.client else None,
        doctor_id=doctor_id,
        patient_id=patient_id,
    )


def require_roles(*allowed_roles: str):
    def _checker(auth: AuthContext = Depends(get_current_auth)) -> AuthContext:
        if auth.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{auth.role}' is not permitted for this resource",
            )
        return auth

    return _checker


def enforce_hospital_tenant(auth: AuthContext, target_hospital_id: str) -> None:
    """Strict zero-cross-leak check: Hospital A can NEVER read/write Hospital B."""
    if auth.role in ("platform_admin", "developer_ops"):
        return
    if auth.role in ("hospital_admin", "hospital_staff"):
        if not auth.hospital_id or auth.hospital_id != target_hospital_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cross-tenant hospital access denied (tenant isolation enforced)",
            )
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Hospital tenant authorization required",
    )


def get_hospital_or_404(db: Session, hospital_id: str) -> Hospital:
    hosp = db.query(Hospital).filter(Hospital.id == hospital_id).first()
    if not hosp:
        raise HTTPException(status_code=404, detail="Hospital not found")
    return hosp


def get_pharmacy_or_404(db: Session, pharmacy_id: str) -> Pharmacy:
    ph = db.query(Pharmacy).filter(Pharmacy.id == pharmacy_id).first()
    if not ph:
        raise HTTPException(status_code=404, detail="Pharmacy not found")
    return ph
