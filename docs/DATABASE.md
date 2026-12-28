# MEDth Database Architecture & RLS Matrix

Normalized SQLAlchemy 2.0 schema targeting **PostgreSQL 16** (with Row-Level Security) and **SQLite** (local dev fallback).

## Core Entity Groups
- **Identity & Security:** `roles`, `users`, `sessions`, `otp_challenges`
- **Hospital Tenants:** `hospitals`, `departments`, `hospital_staff`, `hospital_patient_directory`
- **Doctors:** `doctors`, `doctor_credentials`, `doctor_hospital_affiliations`, `doctor_presence_logs`
- **Patients & Vault:** `patients`, `patient_profiles`, `patient_vault_documents`, `document_versions`
- **Consent & Governance:** `consent_records`, `consent_access_events`, `audit_logs`, `record_retention_policies`
- **Clinical Care:** `appointments`, `consultations`, `prescriptions`, `prescription_versions`, `operations`, `follow_up_records`, `referrals`
- **Diagnostics & Vitals:** `diagnostic_orders`, `diagnostic_reports`, `clinical_annotations`, `patient_vitals`
- **Adherence:** `medications`, `medication_schedules`, `medication_adherence_logs`
- **Pharmacy & Billing:** `pharmacies`, `pharmacy_inventory`, `stock_enquiries`, `pharmacy_orders`, `payments`, `notifications`

## PostgreSQL Row-Level Security (RLS)
- Bootstrap script: [`infra/postgres/001_rls_init.sql`](../infra/postgres/001_rls_init.sql)
- Policy matrix: [`infra/postgres/002_rls_policies.sql`](../infra/postgres/002_rls_policies.sql)
- FastAPI binds transaction-local context on every authenticated request via `set_rls_context()` (`app.current_user_id`, `app.current_role`, `app.current_hospital_id`).
- `audit_logs` and `consent_access_events` have `BEFORE UPDATE OR DELETE` PostgreSQL triggers preventing mutation.
