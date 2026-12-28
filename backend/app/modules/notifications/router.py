"""Internal Notification Centre router (separates live in-app vs simulated SMS/Email/Push adapters)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.deps import AuthContext, get_current_auth
from app.db.session import get_db
from app.models.entities import Notification

router = APIRouter(prefix="/notifications", tags=["Notifications"])


@router.get("")
def list_notifications(auth: AuthContext = Depends(get_current_auth), db: Session = Depends(get_db)):
    rows = (
        db.query(Notification)
        .filter(Notification.user_id == auth.user.id)
        .order_by(Notification.created_at.desc())
        .limit(40)
        .all()
    )
    unread = sum(1 for r in rows if not r.is_read)
    return {
        "unread_count": unread,
        "adapter_status": {
            "in_app": "live",
            "sms": "simulated_adapter_pending_credentials",
            "email": "simulated_adapter_pending_credentials",
            "push": "simulated_adapter_pending_credentials",
        },
        "items": [
            {
                "id": r.id,
                "category": r.category,
                "title": r.title,
                "message": r.message,
                "channel": r.channel,
                "is_simulated_delivery": r.is_simulated_delivery,
                "is_read": r.is_read,
                "action_route": r.action_route,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ],
    }


@router.post("/{notification_id}/read")
def mark_read(notification_id: str, auth: AuthContext = Depends(get_current_auth), db: Session = Depends(get_db)):
    n = db.query(Notification).filter(Notification.id == notification_id, Notification.user_id == auth.user.id).first()
    if not n:
        raise HTTPException(status_code=404, detail="Notification not found")
    n.is_read = True
    db.commit()
    return {"id": n.id, "is_read": True}


@router.post("/read-all")
def mark_all_read(auth: AuthContext = Depends(get_current_auth), db: Session = Depends(get_db)):
    db.query(Notification).filter(Notification.user_id == auth.user.id, Notification.is_read == False).update({"is_read": True})  # noqa: E712
    db.commit()
    return {"status": "all_read"}
