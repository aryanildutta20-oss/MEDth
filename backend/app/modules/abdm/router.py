"""ABDM Interoperability Module (Sandbox-Ready Architecture).

Reference: https://abdm-docs.dev.eka.care/docs/hiecm/v3
IMPORTANT:
- Does NOT claim production integration or ABDM certification.
- MEDth's central Patient Health Vault remains completely independent of ABDM.
- Credentials are read strictly from environment variables (never hardcoded).
"""
from __future__ import annotations

from fastapi import APIRouter

from app.core.config import settings

router = APIRouter(prefix="/abdm", tags=["ABDM Interoperability (Roadmap)"])


@router.get("/status")
def abdm_readiness_status():
    configured = bool(settings.ABDM_CLIENT_ID and settings.ABDM_CLIENT_SECRET)
    return {
        "module": "ABDM HIE-CM v3 Integration Adapter",
        "reference_spec": "https://abdm-docs.dev.eka.care/docs/hiecm/v3",
        "environment": settings.ABDM_ENV,
        "enabled": settings.ABDM_ENABLED and configured,
        "credentials_configured": configured,
        "certification_status": "Not Certified — Interoperability Architecture Prepared (Roadmap)",
        "vault_independence": "MEDth central Patient Health Vault operates independently of ABDM.",
        "components": {
            "ABHA": {"status": "schema_ready", "description": "Optional patient abha_address linkage supported."},
            "HPR": {"status": "schema_ready", "description": "Optional doctor hpr_id linkage supported."},
            "HFR": {"status": "schema_ready", "description": "Optional hospital hfr_id linkage supported."},
            "HIE_CM_v3": {"status": "adapter_stub", "description": "Consent-based care context exchange adapter prepared."},
        },
        "required_env_vars": [
            "ABDM_ENABLED=true",
            "ABDM_ENV=sandbox|production",
            "ABDM_CLIENT_ID",
            "ABDM_CLIENT_SECRET",
            "ABDM_HIP_ID",
            "ABDM_HIU_ID",
        ],
    }
