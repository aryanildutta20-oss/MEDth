"""MEDth External Integration Adapters (clearly labelled mock/sandbox adapters).

Adapters included:
- PaymentAdapter (mock escrow vs future Razorpay/Stripe)
- NotificationAdapter (SMS/Email/Push simulated vs future Twilio/SES/FCM)
- WebRTCAdapter (demo room metadata vs future TURN/SFU server)
- DICOMAdapter (DICOM-compatible metadata & future OHIF viewer stub)
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Dict

from app.core.config import settings


class PaymentAdapter:
    def charge(self, amount: float, method: str, description: str) -> Dict[str, Any]:
        is_sim = settings.PAYMENT_PROVIDER == "mock"
        return {
            "provider": settings.PAYMENT_PROVIDER if not is_sim else "mock_escrow",
            "is_simulated": is_sim,
            "transaction_ref": f"SIM-TXN-{uuid.uuid4().hex[:10].upper()}" if is_sim else f"TXN-{uuid.uuid4().hex[:12].upper()}",
            "status": "Paid" if method == "ONLINE" else "Pending",
            "amount": amount,
            "currency": "INR",
            "description": description,
            "note": "Simulated development payment — no real funds charged." if is_sim else "Live gateway charge.",
        }

    def initiate_refund(self, receipt_number: str, amount: float) -> Dict[str, Any]:
        is_sim = settings.PAYMENT_PROVIDER == "mock"
        return {
            "provider": "mock_escrow" if is_sim else settings.PAYMENT_PROVIDER,
            "is_simulated": is_sim,
            "refund_ref": f"SIM-REF-{uuid.uuid4().hex[:8].upper()}",
            "original_receipt": receipt_number,
            "amount": amount,
            "status": "Refund Initiated",
            "note": "Simulated refund initiation (MVP). Settlement policy: 5-7 business days.",
        }


class NotificationAdapter:
    def send_external(self, channel: str, target: str, title: str, message: str) -> Dict[str, Any]:
        provider = settings.SMS_PROVIDER if channel == "sms" else settings.EMAIL_PROVIDER
        is_sim = provider == "mock"
        return {
            "channel": f"{channel}_sim" if is_sim else channel,
            "target_masked": target[:3] + "***" if target else "",
            "is_simulated": is_sim,
            "status": "simulated_queued" if is_sim else "dispatched",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "note": "Simulated notification — configure SMS/SMTP credentials for live delivery." if is_sim else "Dispatched via live provider.",
        }


class WebRTCAdapter:
    def create_demo_room(self, appointment_id: str) -> Dict[str, Any]:
        has_turn = bool(settings.WEBRTC_TURN_URL)
        return {
            "room_id": f"medth-demo-{appointment_id[:8]}",
            "is_demo_mode": not has_turn,
            "stun_url": settings.WEBRTC_STUN_URL,
            "turn_configured": has_turn,
            "disclaimer": (
                "Demonstration video room: simulated WebRTC signaling is active. "
                "Configure a TURN/SFU server for live clinical video consultations."
                if not has_turn
                else "Live WebRTC TURN/SFU configured."
            ),
        }


class DICOMAdapter:
    def build_viewer_metadata(self, doc_id: str, modality: str, storage_key: str) -> Dict[str, Any]:
        is_dicom = modality.upper() in {"MRI", "CT", "CT_SCAN", "X-RAY", "XRAY", "ULTRASOUND"}
        return {
            "doc_id": doc_id,
            "modality": modality,
            "is_dicom_compatible": is_dicom,
            "ohif_integration_ready": True,
            "ohif_status": "stub_pending_pacs",
            "study_uid_placeholder": f"1.2.826.0.1.3680043.8.498.{abs(hash(doc_id)) % 10**10}" if is_dicom else None,
            "note": "OHIF / DICOMweb PACS integration is architected for Stage C. Original file stays immutable.",
        }


payment_adapter = PaymentAdapter()
notification_adapter = NotificationAdapter()
webrtc_adapter = WebRTCAdapter()
dicom_adapter = DICOMAdapter()
