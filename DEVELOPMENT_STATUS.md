# MEDth — Development Status & Verification Tracker

**Blueprint Reference:** MEDth Unified Product Blueprint v2.2  
**Architecture Stage:** Stage B Functional Full-Stack MVP scaffolded with Stage C adapters prepared.

---

## 1. Completed Features
- **Public Landing Page:** Brand logo, hero, 4 primary entry portals (Hospital, Doctor, Patient, My Store), 8-feature showcase, 4-step workflow diagram, privacy matrix, Light/Dark mode, EN/HI/BN switcher (preserves route & form state), footer, compact ER notice. Admin/Ops **never** appears in public navigation.
- **Authentication & RBAC:** Password hashing (`PBKDF2-HMAC-SHA256`), JWT access tokens, rotating refresh tokens, simulated OTP login/recovery, WebAuthn/Passkey-ready options stub, session login activity, portal-role matching enforcement.
- **Hospital Tenant Isolation:** Unique `hospital_id` scoping on every operational query + PostgreSQL RLS policy scripts (`infra/postgres/001_rls_init.sql`, `002_rls_policies.sql`) + tenant-scoped search.
- **Hospital Portal:** Overview card (Google Maps link, metrics), department drill-down, doctor directory, appointments, operations, prescriptions, active vs restricted-archive patient directory, billing escrow lifecycle (`Paid`, `Unpaid`, `Pending`, `Refund Initiated`, `Refunded`), referral management.
- **Doctor Portal:** Registration (with separate admin verification workflow), Alias ID & QR check-in/out presence scanner + timestamped history, 6 workspace tabs (`Appointments`, `Checkups`, `Operations`, `Vitals & Lab Viewer`, `Prescriptions`, `Follow-ups`), Rx versioning & photo upload, prescription handoff routing, visual post-op green-tick timeline.
- **Doctor Vitals & Lab Viewer:** 7-stage diagnostic order pipeline, encrypted immutable file storage (SHA-256 checksums, short-lived HMAC-signed URLs), inline preview of synthetic MRI/CT/Lab SVGs, DICOM/OHIF metadata stub, separate versioned clinical annotations with red-flag indicators, side-by-side Recharts vitals trends + RED missed-dose adherence overlay.
- **Patient Portal & Central Health Vault:** Personal vault upload/categorization/preview/download, backend-enforced consent ledger (grant, scope, duration, revoke, append-only access history), unified chronological health timeline, appointment booking & demo consultation chat/WebRTC room, medication adherence tracker (`Taken`/`Missed`/`Skipped`, red missed highlights), 24h unreceived medicine alert with `My Store` link, 1-week follow-up reschedule window, daily vitals logging.
- **Hospital A → Hospital B Referral Workflow:** Initiate → Patient Notification → Selective Record Consent → Hospital B Review → Hospital A Active Directory Archived under statutory retention policies (no unconditional hard-delete) + auto-revocation of Hospital A vault access.
- **My Store — Pharmacy Portal:** Medicine catalogue (demo inventory), pharmacist inventory CRUD, backend-enforced Rx verification guard (blocks unverified Rx order creation & dispatch), privacy-preserving stock enquiries (`medical_history_shared: false`), Online (simulated) / COD order lifecycle, delivery handoff updating medication received state.
- **MEDth AI (EN / HI / BN):** Non-diagnostic navigation assistant with strict clinical refusal guardrails, emergency keyword detection & ER triage banner, and route deep-links.
- **Separate Admin / Developer Ops Surface (`/ops/admin`):** Isolated role split (`platform_admin` vs `developer_ops`), doctor/pharmacy verification, hospital onboarding, retention policies, append-only audit log inspection, ABDM status panel.
- **ABDM Interoperability Module:** Sandbox/production config stub (`ABHA`, `HPR`, `HFR`, `HIE-CM v3`) referencing official specs — clearly marked **Not Certified**; Health Vault remains independent.

## 2. Blueprint Reconciliation Note
- **Facial Recognition (Blueprint Slide 5 vs Privacy Rules):** Slide 5 notes optional "Face Re-Auth". Per explicit privacy instructions (*"Do not make facial recognition mandatory. Do not store facial biometric templates."*), MEDth uses Password + OTP + Passkey/WebAuthn-ready step-up verification and stores **zero** biometric templates.

## 3. Partially Completed / Mock Adapters (Stage C Pending Credentials)
| Integration | Current State | Required for Production |
|---|---|---|
| **Payments / Escrow** | Simulated (`mock_escrow`) | Razorpay / Stripe keys & webhook verification |
| **SMS / Email / Push** | Simulated (`notification_adapter`) | Twilio / AWS SES / FCM credentials |
| **Live Video Consultations** | Demo WebRTC room ID + live text chat | TURN/SFU server (e.g., LiveKit / coturn) |
| **DICOM / PACS Viewer** | Immutable inline SVG/PDF/image preview + OHIF StudyUID stub | Orthanc/DICOMweb PACS + OHIF viewer deployment |
| **ABDM HIE-CM v3** | Config/status stub | Sandbox approval, `ABDM_CLIENT_ID`, `ABDM_CLIENT_SECRET`, HIP/HIU registration |
| **Privileged Ops mTLS/VPN** | Role-isolated route & short 15-min admin TTL | Reverse proxy client-cert verification (mTLS), VPN/SSH tunnel, hardware WebAuthn MFA |
| **Background Reminders** | Live `/medications/alerts/24h` endpoint + Celery worker template | Redis + Celery Beat scheduler running in Docker/cloud |

## 4. Known Environment Limitations
- **Node.js / Docker not installed in current shell:** The React/TypeScript frontend (`frontend/`) and `docker-compose.yml` are fully authored, and the FastAPI backend (`backend/`) is installed, seeded, and verified in Python `3.14.5`. Run `npm install && npm run build` in `frontend/` once Node.js 20+ is installed, or run `docker compose up --build`.

## 5. Testing Status
- **Backend Automated QA (`pytest backend/tests/test_medth.py`):** **8 / 8 PASSED**
  - Health & ABDM status disclaimer
  - Auth portal-role mismatch & refresh-token rotation
  - Strict Hospital A vs Hospital B tenant isolation (403 on overview, billing, patients, operations, appointments, search)
  - Vault consent grant, short-lived signed URL download, & immediate revocation block
  - Hospital A → B referral, Hospital A archival retention & Hospital B review
  - Doctor Alias/QR presence update, immutable report annotations, Rx versioning & 24h alert
  - Privacy-preserving pharmacy enquiry (`medical_history_shared: false`) & server-side Rx guard
  - MEDth AI EN/HI/BN navigation + clinical refusal + ER banner + Admin/Developer Ops RBAC split
