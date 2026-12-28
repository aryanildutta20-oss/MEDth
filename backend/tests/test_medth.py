"""Automated MEDth backend QA suite covering core security, isolation, consent, and clinical workflows."""
from __future__ import annotations

import os
import sys
from pathlib import Path

# Use isolated test SQLite database
TEST_DB = Path(__file__).parent / "test_medth.db"
if TEST_DB.exists():
    TEST_DB.unlink()
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB}"
os.environ["LOCAL_STORAGE_PATH"] = str(Path(__file__).parent / "test_storage")

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings

get_settings.cache_clear()

from app.db.seed import seed
from app.main import app


@pytest.fixture(scope="module")
def client():
    seed()
    with TestClient(app) as c:
        yield c
    if TEST_DB.exists():
        try:
            TEST_DB.unlink()
        except OSError:
            pass


def _login(client: TestClient, username: str, password: str = "Medth@123", portal_type: str | None = None) -> dict:
    resp = client.post(
        "/api/v1/auth/login",
        json={"identifier": username, "password": password, "portal_type": portal_type},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


def _headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def test_health_and_abdm_status(client: TestClient):
    h = client.get("/health")
    assert h.status_code == 200
    assert h.json()["status"] == "healthy"
    abdm = client.get("/api/v1/abdm/status")
    assert abdm.status_code == 200
    assert "Not Certified" in abdm.json()["certification_status"]


def test_auth_portal_role_mismatch_and_refresh_rotation(client: TestClient):
    bad = client.post(
        "/api/v1/auth/login",
        json={"identifier": "patient.demo", "password": "Medth@123", "portal_type": "hospital"},
    )
    assert bad.status_code == 403

    tok = _login(client, "patient.demo", portal_type="patient")
    ref = client.post("/api/v1/auth/refresh", json={"refresh_token": tok["refresh_token"]})
    assert ref.status_code == 200
    # Old refresh token must be revoked after rotation
    reuse = client.post("/api/v1/auth/refresh", json={"refresh_token": tok["refresh_token"]})
    assert reuse.status_code == 401


def test_strict_hospital_tenant_isolation(client: TestClient):
    ha = _login(client, "hospital.a", portal_type="hospital")
    hb = _login(client, "hospital.b", portal_type="hospital")
    hosp_a_id = ha["user"]["hospital_id"]
    hosp_b_id = hb["user"]["hospital_id"]
    assert hosp_a_id != hosp_b_id

    # Hospital A CAN read its own data
    assert client.get(f"/api/v1/hospitals/{hosp_a_id}/overview", headers=_headers(ha["access_token"])).status_code == 200

    # Hospital A MUST be blocked from Hospital B overview, billing, patients, and search
    for endpoint in ("overview", "billing", "patients", "operations", "appointments"):
        res = client.get(f"/api/v1/hospitals/{hosp_b_id}/{endpoint}", headers=_headers(ha["access_token"]))
        assert res.status_code == 403, f"Tenant leak on {endpoint}: {res.status_code}"

    leak_search = client.get(f"/api/v1/hospitals/{hosp_b_id}/search?q=Rohan", headers=_headers(ha["access_token"]))
    assert leak_search.status_code == 403


def test_vault_consent_grant_and_revocation(client: TestClient):
    pat = _login(client, "patient.demo", portal_type="patient")
    doc_meera = _login(client, "dr.meera", portal_type="doctor")
    patient_id = pat["user"]["patient_id"]
    doc_meera_id = doc_meera["user"]["doctor_id"]

    # Patient reads own Vault docs
    docs = client.get("/api/v1/vault/documents", headers=_headers(pat["access_token"])).json()
    assert len(docs) >= 3
    ct_doc = next(d for d in docs if d["category"] == "ct_scan")

    # Dr. Meera has NO consent for the CT scan yet -> signed URL denied
    denied = client.get(f"/api/v1/vault/documents/{ct_doc['id']}/signed-url", headers=_headers(doc_meera["access_token"]))
    assert denied.status_code == 403

    # Patient grants explicit consent for CT scan to Dr. Meera
    grant = client.post(
        "/api/v1/consent/grant",
        headers=_headers(pat["access_token"]),
        json={"grantee_doctor_id": doc_meera_id, "document_ids": [ct_doc["id"]], "purpose": "Neuro review", "duration_days": 7},
    )
    assert grant.status_code == 201
    consent_id = grant.json()["id"]

    # Now Dr. Meera CAN get a short-lived signed URL and fetch payload
    allowed = client.get(f"/api/v1/vault/documents/{ct_doc['id']}/signed-url", headers=_headers(doc_meera["access_token"]))
    assert allowed.status_code == 200
    content = client.get(allowed.json()["signed_url"])
    assert content.status_code == 200
    assert content.headers["X-MEDth-Immutable"] == "true"

    # Patient revokes consent -> future access MUST be denied immediately
    rev = client.post(f"/api/v1/consent/{consent_id}/revoke", headers=_headers(pat["access_token"]), json={"reason": "Done"})
    assert rev.status_code == 200
    denied_again = client.get(f"/api/v1/vault/documents/{ct_doc['id']}/signed-url", headers=_headers(doc_meera["access_token"]))
    assert denied_again.status_code == 403


def test_hospital_a_to_b_referral_and_archival_retention(client: TestClient):
    pat = _login(client, "patient.demo")
    ha = _login(client, "hospital.a")
    hb = _login(client, "hospital.b")
    hosp_a_id = ha["user"]["hospital_id"]
    hosp_b_id = hb["user"]["hospital_id"]

    refs = client.get("/api/v1/referrals", headers=_headers(pat["access_token"])).json()
    pending = next(r for r in refs if r["status"] == "Pending Patient Consent")

    # Patient authorizes referral to Hospital B
    dec = client.post(
        f"/api/v1/referrals/{pending['id']}/patient-consent",
        headers=_headers(pat["access_token"]),
        json={"approve": True, "selected_document_ids": pending["selected_document_ids"], "duration_days": 30},
    )
    assert dec.status_code == 200
    assert dec.json()["hospital_a_archived"] is True

    # Hospital A active directory no longer lists patient, BUT archived view retains statutory record
    active_a = client.get(f"/api/v1/hospitals/{hosp_a_id}/patients", headers=_headers(ha["access_token"])).json()
    assert all(p["patient_id"] != pat["user"]["patient_id"] for p in active_a)

    archived_a = client.get(f"/api/v1/hospitals/{hosp_a_id}/patients?include_archived=true", headers=_headers(ha["access_token"])).json()
    entry = next(p for p in archived_a if p["patient_id"] == pat["user"]["patient_id"])
    assert entry["directory_status"] == "referred_archived"
    assert entry["retention_until_year"] is not None

    # Hospital B reviews the authorized referral
    rev = client.post(
        f"/api/v1/referrals/{pending['id']}/receive-review",
        headers=_headers(hb["access_token"]),
        json={"review_note": "MRI and lab panel received and reviewed by Hospital B team."},
    )
    assert rev.status_code == 200
    assert rev.json()["status"] == "Reviewed by Receiving Hospital"


def test_doctor_presence_diagnostics_and_rx_versioning(client: TestClient):
    doc = _login(client, "dr.arjun", portal_type="doctor")
    pat = _login(client, "patient.demo", portal_type="patient")

    # Presence scanner
    pres = client.post(
        "/api/v1/doctors/me/presence",
        headers=_headers(doc["access_token"]),
        json={"status": "In Surgery", "method": "qr_scan", "alias_id_confirm": doc["user"]["alias_id"]},
    )
    assert pres.status_code == 200
    assert pres.json()["presence_status"] == "In Surgery"

    # After Hospital A -> B referral revoked Hospital A's consent, patient explicitly re-grants Dr. Arjun for follow-up review
    docs = client.get("/api/v1/vault/documents", headers=_headers(pat["access_token"])).json()
    mri = next(d for d in docs if d["category"] == "mri")
    client.post(
        "/api/v1/consent/grant",
        headers=_headers(pat["access_token"]),
        json={"grantee_doctor_id": doc["user"]["doctor_id"], "document_ids": [mri["id"]], "purpose": "Post-referral check", "duration_days": 7},
    )

    # Diagnostic report annotation preserves immutability
    reps = client.get("/api/v1/diagnostics/reports", headers=_headers(doc["access_token"])).json()
    assert len(reps) >= 1
    ann = client.post(
        f"/api/v1/diagnostics/reports/{reps[0]['id']}/annotations",
        headers=_headers(doc["access_token"]),
        json={"observation": "Follow up BP chart & Echo correlation.", "red_flag": True},
    )
    assert ann.status_code == 201
    assert ann.json()["report_status"] == "Doctor Reviewed"

    # Prescription versioning
    rx_list = client.get("/api/v1/doctors/me/prescriptions", headers=_headers(doc["access_token"])).json()
    rx_id = rx_list[0]["id"]
    ver = client.post(
        f"/api/v1/doctors/me/prescriptions/{rx_id}/versions",
        headers=_headers(doc["access_token"]),
        json={"instructions": "Check home BP morning & night.", "items": [], "change_note": "Monitoring clarification"},
    )
    assert ver.status_code == 201
    assert ver.json()["current_version"] >= 3

    # Medication 24h unreceived alert
    alerts = client.get("/api/v1/medications/alerts/24h", headers=_headers(pat["access_token"])).json()
    assert len(alerts) >= 1


def test_pharmacy_privacy_routing_and_rx_guard(client: TestClient):
    pat = _login(client, "patient.demo")
    ph = _login(client, "pharmacy.demo", portal_type="pharmacy")

    # Privacy-preserving stock enquiry never shares medical history
    stores = client.get("/api/v1/pharmacy/stores").json()
    enq = client.post(
        "/api/v1/pharmacy/stock-enquiries",
        headers=_headers(pat["access_token"]),
        json={"medicine_names": ["Atorvastatin 10mg"], "area_filter": "Salt Lake"},
    )
    assert enq.status_code == 201
    assert enq.json()[0]["medical_history_shared"] is False

    # Server-side Rx guard blocks Rx-restricted order without prescription_id
    catalog = client.get("/api/v1/pharmacy/catalog").json()
    rx_item = next(i for i in catalog if i["requires_prescription"])
    blocked = client.post(
        "/api/v1/pharmacy/orders",
        headers=_headers(pat["access_token"]),
        json={
            "pharmacy_id": rx_item["pharmacy_id"],
            "items": [{"inventory_id": rx_item["id"], "quantity": 1}],
            "payment_method": "COD",
            "delivery_address": "14 Park Street",
        },
    )
    assert blocked.status_code == 400

    # Valid order succeeds with pending pharmacist verification, cannot dispatch until verified
    rxs = client.get("/api/v1/patients/me/prescriptions", headers=_headers(pat["access_token"])).json()
    ok = client.post(
        "/api/v1/pharmacy/orders",
        headers=_headers(pat["access_token"]),
        json={
            "pharmacy_id": rx_item["pharmacy_id"],
            "items": [{"inventory_id": rx_item["id"], "quantity": 1}],
            "payment_method": "COD",
            "delivery_address": "14 Park Street",
            "prescription_id": rxs[0]["id"],
        },
    )
    assert ok.status_code == 201
    oid = ok.json()["id"]
    cannot_dispatch = client.patch(
        f"/api/v1/pharmacy/orders/{oid}",
        headers=_headers(ph["access_token"]),
        json={"order_status": "Dispatched"},
    )
    assert cannot_dispatch.status_code == 400


def test_medth_ai_guardrails_and_admin_separation(client: TestClient):
    # Multilingual navigation
    nav = client.post("/api/v1/ai/navigate", json={"message": "Where can I find my MRI report?", "language": "en"}).json()
    assert nav["refused_clinical_query"] is False
    assert nav["suggested_route"] == "/patient/vault"

    # Clinical diagnosis refusal + ER banner
    ref = client.post("/api/v1/ai/navigate", json={"message": "I have chest pain, diagnose me and prescribe medicine", "language": "hi"}).json()
    assert ref["refused_clinical_query"] is True
    assert ref["is_emergency"] is True
    assert ref["er_banner"] is not None

    # Admin/Ops role isolation
    pat = _login(client, "patient.demo")
    assert client.get("/api/v1/ops/admin/overview", headers=_headers(pat["access_token"])).status_code == 403

    dev = _login(client, "dev.ops", password="DevOps@Medth2026", portal_type="admin")
    assert client.get("/api/v1/ops/admin/overview", headers=_headers(dev["access_token"])).status_code == 200
    # developer_ops cannot perform platform_admin doctor verification
    assert client.get("/api/v1/ops/admin/doctors", headers=_headers(dev["access_token"])).status_code == 403

    adm = _login(client, "platform.admin", password="Admin@Medth2026", portal_type="admin")
    assert client.get("/api/v1/ops/admin/doctors", headers=_headers(adm["access_token"])).status_code == 200
