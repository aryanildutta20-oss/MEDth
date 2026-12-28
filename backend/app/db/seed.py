"""Idempotent synthetic seed script for MEDth development & hackathon demonstrations.

All names, phones, medical IDs, scans, and financial entries are 100% synthetic.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from app.core.security import hash_password, utcnow
from app.core.storage import storage
from app.db.session import Base, SessionLocal, engine
from app.models.entities import (
    Appointment,
    AuditLog,
    ClinicalAnnotation,
    ConsentRecord,
    Consultation,
    Department,
    DiagnosticOrder,
    DiagnosticReport,
    Doctor,
    DoctorHospitalAffiliation,
    DoctorPresenceLog,
    FollowUpRecord,
    Hospital,
    HospitalPatientDirectory,
    Medication,
    MedicationAdherenceLog,
    MedicationSchedule,
    Notification,
    OperationRecord,
    Patient,
    PatientProfile,
    PatientVaultDocument,
    PatientVital,
    Payment,
    Pharmacy,
    PharmacyInventory,
    PharmacyOrder,
    Prescription,
    PrescriptionVersion,
    RecordRetentionPolicy,
    Referral,
    Role,
    StockEnquiry,
    User,
)


def _sample_scan_svg(title: str, subtitle: str, accent: str = "#159C91") -> bytes:
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="800" height="520" viewBox="0 0 800 520">
  <rect width="800" height="520" fill="#0B192C"/>
  <rect x="24" y="24" width="752" height="472" rx="14" fill="#10253E" stroke="{accent}" stroke-width="2" stroke-opacity="0.5"/>
  <g stroke="#1E3F66" stroke-width="1" opacity="0.45">
    <line x1="24" y1="140" x2="776" y2="140"/>
    <line x1="24" y1="260" x2="776" y2="260"/>
    <line x1="24" y1="380" x2="776" y2="380"/>
    <line x1="200" y1="24" x2="200" y2="496"/>
    <line x1="400" y1="24" x2="400" y2="496"/>
    <line x1="600" y1="24" x2="600" y2="496"/>
  </g>
  <ellipse cx="400" cy="255" rx="125" ry="150" fill="none" stroke="#9BD6FF" stroke-width="6" opacity="0.65"/>
  <ellipse cx="400" cy="255" rx="95" ry="120" fill="#17365D" opacity="0.75"/>
  <ellipse cx="372" cy="235" rx="22" ry="38" fill="#0B192C" opacity="0.8"/>
  <ellipse cx="428" cy="235" rx="22" ry="38" fill="#0B192C" opacity="0.8"/>
  <circle cx="442" cy="218" r="14" fill="#F59E0B" opacity="0.4" stroke="#FBBF24" stroke-width="2"/>
  <text x="48" y="64" fill="#E6F1FF" font-family="Inter, Arial, sans-serif" font-size="22" font-weight="700">{title}</text>
  <text x="48" y="92" fill="#8FB3D9" font-family="Inter, Arial, sans-serif" font-size="14">{subtitle}</text>
  <text x="48" y="468" fill="{accent}" font-family="monospace" font-size="13">SYNTHETIC DEMO IMAGING · IMMUTABLE ORIGINAL · MEDth VAULT</text>
  <text x="580" y="468" fill="#8FB3D9" font-family="monospace" font-size="12">OHIF/DICOM READY</text>
</svg>"""
    return svg.encode("utf-8")


def _sample_lab_svg(title: str, rows: list[tuple[str, str, str]]) -> bytes:
    y = 140
    lines = []
    for k, v, status in rows:
        color = "#EF4444" if status == "HIGH" else "#10B981"
        lines.append(
            f'<text x="56" y="{y}" fill="#17365D" font-family="Inter, Arial, sans-serif" font-size="16" font-weight="600">{k}</text>'
            f'<text x="380" y="{y}" fill="#0F172A" font-family="monospace" font-size="16">{v}</text>'
            f'<text x="640" y="{y}" fill="{color}" font-family="Inter, Arial, sans-serif" font-size="14" font-weight="700">{status}</text>'
            f'<line x1="56" y1="{y+16}" x2="744" y2="{y+16}" stroke="#E2E8F0" stroke-width="1"/>'
        )
        y += 52
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="800" height="500" viewBox="0 0 800 500">
  <rect width="800" height="500" fill="#FFFFFF"/>
  <rect x="0" y="0" width="800" height="90" fill="#17365D"/>
  <text x="56" y="46" fill="#FFFFFF" font-family="Inter, Arial, sans-serif" font-size="22" font-weight="700">{title}</text>
  <text x="56" y="72" fill="#A3C7EA" font-family="Inter, Arial, sans-serif" font-size="13">MEDth Verified Synthetic Lab Report · Immutable Copy</text>
  {''.join(lines)}
  <text x="56" y="460" fill="#64748B" font-family="monospace" font-size="12">Synthetic demonstration data only. Not for clinical decision-making.</text>
</svg>"""
    return svg.encode("utf-8")


def seed() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if db.query(User).filter(User.username == "patient.demo").first():
            print("Database already seeded.")
            return

        # 1. Roles
        role_defs = [
            ("patient", "Patient / Healthcare Receiver"),
            ("doctor", "Registered Medical Practitioner"),
            ("hospital_admin", "Hospital Tenant Administrator"),
            ("hospital_staff", "Hospital Operations Coordinator"),
            ("pharmacist", "Verified Pharmacy Dispenser"),
            ("platform_admin", "Platform Administrator (Separate Ops Surface)"),
            ("developer_ops", "Developer Infrastructure Ops (Separate Surface)"),
        ]
        for name, desc in role_defs:
            db.add(Role(name=name, description=desc))
        db.flush()

        # 2. Retention Policies
        policies = [
            ("medico_legal_records", 7, "restricted_archive", "Statutory medico-legal & clinical retention schedule", True),
            ("billing_receipts", 8, "restricted_accounts_archive", "Accounting & tax audit retention policy", True),
            ("consent_audit_logs", 10, "append_only_immutable", "Security governance & DPDP readiness", False),
            ("active_operational_copies", 0, "purge_on_referral_archive", "Data minimisation on completed referral", True),
        ]
        for cat, yrs, mode, basis, auto_rev in policies:
            db.add(
                RecordRetentionPolicy(
                    record_category=cat,
                    retention_years=yrs,
                    archive_mode=mode,
                    legal_basis=basis,
                    auto_revoke_central_vault_access=auto_rev,
                )
            )

        # 3. Hospitals (Two distinct tenants for strict isolation testing!)
        hosp_a = Hospital(
            code="MED-KOL-001",
            name="Apollo East Multispeciality Hospital",
            contact_number="+91 33 4012 8800",
            emergency_number="+91 33 4012 8899",
            email="ops@apolloeast.medth.example",
            address="58 Canal Circular Road, Salt Lake Sector V",
            city="Kolkata",
            state="West Bengal",
            google_maps_url="https://maps.google.com/?q=Salt+Lake+Sector+V+Kolkata",
            hfr_id="IN1910000123 (Sandbox Placeholder)",
        )
        hosp_b = Hospital(
            code="MED-KOL-002",
            name="Beacon Heart & Neuro Institute",
            contact_number="+91 33 4099 7700",
            emergency_number="+91 33 4099 7799",
            email="desk@beaconheart.medth.example",
            address="12 EM Bypass, Mukundapur",
            city="Kolkata",
            state="West Bengal",
            google_maps_url="https://maps.google.com/?q=Mukundapur+Kolkata",
            hfr_id="IN1910000456 (Sandbox Placeholder)",
        )
        db.add_all([hosp_a, hosp_b])
        db.flush()

        # 4. Departments
        da_cardio = Department(hospital_id=hosp_a.id, name="Cardiology", description="Interventional & Preventive Cardiology", contact_number="Ext. 201", availability_status="Open 24x7")
        da_neuro = Department(hospital_id=hosp_a.id, name="Neurology", description="Brain, Spine & Stroke Care", contact_number="Ext. 204", availability_status="Mon–Sat 08:00–20:00")
        da_ortho = Department(hospital_id=hosp_a.id, name="Orthopaedics", description="Joint Replacement & Sports Injury", contact_number="Ext. 210", availability_status="Mon–Sat 09:00–18:00")
        db_cardio = Department(hospital_id=hosp_b.id, name="Cardiac Surgery", description="Bypass, Valve & Rhythm Procedures", contact_number="Ext. 101", availability_status="Open 24x7")
        db_neuro = Department(hospital_id=hosp_b.id, name="Neuro Diagnostics", description="MRI, CT & Electrophysiology", contact_number="Ext. 112", availability_status="Open 24x7")
        db.add_all([da_cardio, da_neuro, da_ortho, db_cardio, db_neuro])
        db.flush()

        # 5. Pharmacies
        ph1 = Pharmacy(
            name="MEDth Care Pharmacy — Salt Lake",
            license_number="WB-KOL-PH-10942",
            area="Salt Lake",
            address="Block EP, Sector V, Kolkata 700091",
            contact_number="+91 98300 11220",
        )
        ph2 = Pharmacy(
            name="HealthBridge Dispensary — Ballygunge",
            license_number="WB-KOL-PH-20418",
            area="Ballygunge",
            address="24 Gariahat Road, Kolkata 700019",
            contact_number="+91 98300 33440",
        )
        db.add_all([ph1, ph2])
        db.flush()

        # 6. Users (easy deterministic demo credentials clearly shown on dev login UI)
        u_ha = User(username="hospital.a", email="admin@apolloeast.medth.example", phone="+919000000001", full_name="Anirban Sen (Hospital A Admin)", password_hash=hash_password("Medth@123"), role_name="hospital_admin", hospital_id=hosp_a.id, is_verified=True)
        u_hb = User(username="hospital.b", email="admin@beaconheart.medth.example", phone="+919000000002", full_name="Priya Bose (Hospital B Admin)", password_hash=hash_password("Medth@123"), role_name="hospital_admin", hospital_id=hosp_b.id, is_verified=True)
        u_doc1 = User(username="dr.arjun", email="dr.arjun@medth.example", phone="+919000000010", full_name="Dr. Arjun Mukherjee", password_hash=hash_password("Medth@123"), role_name="doctor", is_verified=True)
        u_doc2 = User(username="dr.meera", email="dr.meera@medth.example", phone="+919000000011", full_name="Dr. Meera Chatterjee", password_hash=hash_password("Medth@123"), role_name="doctor", is_verified=True)
        u_doc3 = User(username="dr.kabir", email="dr.kabir@medth.example", phone="+919000000012", full_name="Dr. Kabir Verma", password_hash=hash_password("Medth@123"), role_name="doctor", is_verified=False)
        u_pat1 = User(username="patient.demo", email="arya.das@medth.example", phone="+919876543210", full_name="Riya Dasgupta", password_hash=hash_password("Medth@123"), role_name="patient", is_verified=True)
        u_pat2 = User(username="patient.two", email="rohan.roy@medth.example", phone="+919876543211", full_name="Rohan Roy", password_hash=hash_password("Medth@123"), role_name="patient", is_verified=True)
        u_ph1 = User(username="pharmacy.demo", email="ph1@medth.example", phone="+919000000020", full_name="Suman Ghosh (Pharmacist)", password_hash=hash_password("Medth@123"), role_name="pharmacist", pharmacy_id=ph1.id, is_verified=True)
        u_admin = User(username="platform.admin", email="admin@ops.medth.example", phone="+919000000090", full_name="MEDth Platform Admin", password_hash=hash_password("Admin@Medth2026"), role_name="platform_admin", is_verified=True)
        u_dev = User(username="dev.ops", email="devops@ops.medth.example", phone="+919000000091", full_name="MEDth Developer Ops", password_hash=hash_password("DevOps@Medth2026"), role_name="developer_ops", is_verified=True)
        db.add_all([u_ha, u_hb, u_doc1, u_doc2, u_doc3, u_pat1, u_pat2, u_ph1, u_admin, u_dev])
        db.flush()

        # 7. Doctors & Affiliations
        d1 = Doctor(
            user_id=u_doc1.id, alias_id="MED-DR-A104C", full_name="Dr. Arjun Mukherjee",
            primary_phone="+919000000010", secondary_phone="+913340128811",
            qualifications="MBBS, MD (Medicine), DM (Cardiology)", specialty="Cardiology",
            medical_registration_id="WBMC-74821", verification_status="verified",
            presence_status="On Duty", chamber_timings="Mon–Fri 09:00–13:30", consultation_fee=900.0,
        )
        d2 = Doctor(
            user_id=u_doc2.id, alias_id="MED-DR-B209F", full_name="Dr. Meera Chatterjee",
            primary_phone="+919000000011", qualifications="MBBS, MS, MCh (Neurosurgery)",
            specialty="Neurology", medical_registration_id="WBMC-81209", verification_status="verified",
            presence_status="In Surgery", chamber_timings="Tue–Sat 10:00–15:00", consultation_fee=1200.0,
        )
        d3 = Doctor(
            user_id=u_doc3.id, alias_id="MED-DR-C318E", full_name="Dr. Kabir Verma",
            primary_phone="+919000000012", qualifications="MBBS, MS (Orthopaedics)",
            specialty="Orthopaedics", medical_registration_id="WBMC-90455", verification_status="pending",
            presence_status="Off Duty", chamber_timings="Mon, Wed, Fri 14:00–18:00", consultation_fee=750.0,
        )
        db.add_all([d1, d2, d3])
        db.flush()

        db.add_all([
            DoctorHospitalAffiliation(doctor_id=d1.id, hospital_id=hosp_a.id, department_id=da_cardio.id, chamber_timings="Mon–Fri 09:00–13:30"),
            DoctorHospitalAffiliation(doctor_id=d2.id, hospital_id=hosp_a.id, department_id=da_neuro.id, chamber_timings="Tue–Thu 10:00–14:00"),
            DoctorHospitalAffiliation(doctor_id=d2.id, hospital_id=hosp_b.id, department_id=db_neuro.id, chamber_timings="Fri–Sat 11:00–16:00"),
            DoctorHospitalAffiliation(doctor_id=d3.id, hospital_id=hosp_a.id, department_id=da_ortho.id, chamber_timings="Mon, Wed, Fri 14:00–18:00"),
            DoctorPresenceLog(doctor_id=d1.id, hospital_id=hosp_a.id, status="On Duty", method="qr_scan", note="Morning OPD check-in"),
            DoctorPresenceLog(doctor_id=d2.id, hospital_id=hosp_a.id, status="In Surgery", method="alias_id", note="OT-02 neuro procedure"),
        ])

        # 8. Patients & Hospital Directories
        p1 = Patient(
            user_id=u_pat1.id, medth_uid="MED-PT-908412", abha_address="riya.dasgupta@abdm (placeholder)",
            full_name="Riya Dasgupta", phone="+919876543210", date_of_birth="1991-06-14", age=35,
            sex="Female", address="14 Park Street, Kolkata 700016", blood_group="B+",
            emergency_contact_name="Sourav Dasgupta", emergency_contact_phone="+919876543299",
        )
        p2 = Patient(
            user_id=u_pat2.id, medth_uid="MED-PT-442198",
            full_name="Rohan Roy", phone="+919876543211", date_of_birth="1986-11-02", age=40,
            sex="Male", address="88 Rashbehari Avenue, Kolkata 700029", blood_group="O+",
            emergency_contact_name="Nandini Roy", emergency_contact_phone="+919876543288",
        )
        db.add_all([p1, p2])
        db.flush()
        db.add_all([
            PatientProfile(patient_id=p1.id, allergies_summary="Penicillin (mild rash)", chronic_conditions_summary="Mild hypertension", preferred_pharmacy_area="Salt Lake", preventive_care_notes="Annual lipid profile recommended", vaccination_status_summary="Influenza & COVID-19 boosters complete"),
            PatientProfile(patient_id=p2.id, preferred_pharmacy_area="Ballygunge"),
            HospitalPatientDirectory(hospital_id=hosp_a.id, patient_id=p1.id, directory_status="active"),
            HospitalPatientDirectory(hospital_id=hosp_b.id, patient_id=p2.id, directory_status="active"),
        ])

        # 9. Central Patient Health Vault Documents (real previewable synthetic SVG scans!)
        mri_bytes = _sample_scan_svg("MRI Brain (Axial T2-FLAIR)", "Patient: Riya Dasgupta · Apollo East · Study 2026-12-18", "#159C91")
        ct_bytes = _sample_scan_svg("Chest HRCT Scan", "Patient: Riya Dasgupta · Beacon Diagnostics · Study 2026-11-22", "#3978B8")
        blood_bytes = _sample_lab_svg("Complete Blood Count & Lipid Panel", [
            ("Hemoglobin", "12.8 g/dL (Ref 12–15.5)", "NORMAL"),
            ("HbA1c", "5.8 % (Ref <5.7)", "HIGH"),
            ("LDL Cholesterol", "142 mg/dL (Ref <100)", "HIGH"),
            ("HDL Cholesterol", "52 mg/dL (Ref >40)", "NORMAL"),
            ("Blood Pressure (Avg)", "134 / 86 mmHg", "HIGH"),
        ])
        mri_st = storage.put_bytes(f"vault/{p1.id}", "mri_brain.svg", mri_bytes)
        ct_st = storage.put_bytes(f"vault/{p1.id}", "hrct_chest.svg", ct_bytes)
        bl_st = storage.put_bytes(f"vault/{p1.id}", "cbc_lipid_panel.svg", blood_bytes)

        vdoc_mri = PatientVaultDocument(
            patient_id=p1.id, originating_hospital_id=hosp_a.id, uploaded_by_user_id=u_doc1.id,
            title="Brain MRI — Axial T2-FLAIR", category="mri", modality="MRI",
            facility_name=hosp_a.name, document_date="2026-12-18", document_status="synced",
            storage_key=mri_st["storage_key"], storage_backend=mri_st["storage_backend"],
            content_type="image/svg+xml", size_bytes=mri_st["size_bytes"], checksum_sha256=mri_st["checksum_sha256"],
        )
        vdoc_ct = PatientVaultDocument(
            patient_id=p1.id, originating_hospital_id=hosp_b.id, uploaded_by_user_id=u_pat1.id,
            title="Chest HRCT Imaging", category="ct_scan", modality="CT",
            facility_name=hosp_b.name, document_date="2026-11-22", document_status="verified",
            storage_key=ct_st["storage_key"], storage_backend=ct_st["storage_backend"],
            content_type="image/svg+xml", size_bytes=ct_st["size_bytes"], checksum_sha256=ct_st["checksum_sha256"],
        )
        vdoc_lab = PatientVaultDocument(
            patient_id=p1.id, originating_hospital_id=hosp_a.id, uploaded_by_user_id=u_doc1.id,
            title="CBC & Lipid Profile Panel", category="blood_report", modality="Blood",
            facility_name=hosp_a.name, document_date="2026-12-20", document_status="synced",
            storage_key=bl_st["storage_key"], storage_backend=bl_st["storage_backend"],
            content_type="image/svg+xml", size_bytes=bl_st["size_bytes"], checksum_sha256=bl_st["checksum_sha256"],
        )
        db.add_all([vdoc_mri, vdoc_ct, vdoc_lab])
        db.flush()

        # 10. Consent Record (Hospital A / Dr. Arjun authorized on MRI + Blood Report)
        c1 = ConsentRecord(
            patient_id=p1.id, grantee_hospital_id=hosp_a.id, grantee_doctor_id=d1.id,
            document_ids_json=json.dumps([vdoc_mri.id, vdoc_lab.id]),
            scope="selected_documents", purpose="Cardiology & Neurology follow-up consultation",
            status="active", expires_at=utcnow() + timedelta(days=45),
        )
        db.add(c1)
        db.flush()

        # 11. Diagnostic Orders & Reports + Immutable Clinical Annotation
        ord1 = DiagnosticOrder(
            hospital_id=hosp_a.id, doctor_id=d1.id, patient_id=p1.id,
            test_title="Brain MRI — Axial T2-FLAIR", modality="MRI", priority="urgent",
            status="Doctor Reviewed",
            stage_history_json=json.dumps([
                {"stage": "Ordered", "timestamp": "2026-12-16T09:10:00Z", "by": "Dr. Arjun Mukherjee"},
                {"stage": "Scheduled", "timestamp": "2026-12-17T11:00:00Z", "by": "Apollo Diagnostics Desk"},
                {"stage": "Report Uploaded", "timestamp": "2026-12-18T16:40:00Z", "by": "Radiology Dept"},
                {"stage": "Doctor Reviewed", "timestamp": "2026-12-19T10:20:00Z", "by": "Dr. Arjun Mukherjee"},
            ]),
        )
        ord2 = DiagnosticOrder(
            hospital_id=hosp_a.id, doctor_id=d1.id, patient_id=p1.id,
            test_title="2D Echocardiogram", modality="Ultrasound", priority="routine",
            status="Processing",
            stage_history_json=json.dumps([
                {"stage": "Ordered", "timestamp": "2026-12-26T10:00:00Z", "by": "Dr. Arjun Mukherjee"},
                {"stage": "Scheduled", "timestamp": "2026-12-27T08:30:00Z", "by": "Cardio Echo Desk"},
                {"stage": "Processing", "timestamp": "2026-12-28T09:15:00Z", "by": "Echo Lab"},
            ]),
        )
        db.add_all([ord1, ord2])
        db.flush()

        rep_mri = DiagnosticReport(
            order_id=ord1.id, vault_document_id=vdoc_mri.id, hospital_id=hosp_a.id, patient_id=p1.id,
            title="Brain MRI — Axial T2-FLAIR", modality="MRI", report_date="2026-12-18",
            facility_name=hosp_a.name, status="Doctor Reviewed", is_red_flagged=True,
        )
        rep_lab = DiagnosticReport(
            vault_document_id=vdoc_lab.id, hospital_id=hosp_a.id, patient_id=p1.id,
            title="CBC & Lipid Profile Panel", modality="Blood", report_date="2026-12-20",
            facility_name=hosp_a.name, status="Report Uploaded", is_red_flagged=False,
        )
        db.add_all([rep_mri, rep_lab])
        db.flush()
        db.add(
            ClinicalAnnotation(
                report_id=rep_mri.id, doctor_id=d2.id,
                observation="Focal hyperintensity noted right frontal lobe; correlate with BP trend and missed antihypertensive doses. Urgent neuro follow-up scheduled.",
                red_flag=True, reviewed_status="Reviewed", version_number=1,
            )
        )

        # 12. Vitals History (7 days for rich Recharts plots)
        base_date = datetime.now(timezone.utc).date() - timedelta(days=6)
        vitals_series = [
            (138, 88, 128, 76, 6.2, 5400),
            (134, 86, 121, 74, 6.8, 6800),
            (142, 90, 136, 82, 5.4, 4100),
            (131, 84, 118, 72, 7.1, 7500),
            (129, 82, 115, 70, 7.4, 8200),
            (136, 85, 126, 78, 6.5, 6100),
            (128, 81, 112, 71, 7.5, 8900),
        ]
        for idx, (sbp, dbp, glu, hr, slp, stp) in enumerate(vitals_series):
            db.add(
                PatientVital(
                    patient_id=p1.id,
                    recorded_date=(base_date + timedelta(days=idx)).strftime("%Y-%m-%d"),
                    systolic_bp=sbp, diastolic_bp=dbp, blood_glucose_mg_dl=glu,
                    heart_rate_bpm=hr, sleep_hours=slp, activity_steps=stp,
                )
            )

        # 13. Appointments, Consultation, Prescriptions, Operations, Follow-ups
        today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        tomorrow_str = (datetime.now(timezone.utc) + timedelta(days=1)).strftime("%Y-%m-%d")
        a1 = Appointment(
            hospital_id=hosp_a.id, department_id=da_cardio.id, doctor_id=d1.id, patient_id=p1.id,
            appointment_date=today_str, slot_time="10:30", appointment_type="online",
            status="Confirmed", reason="BP review & lipid report discussion",
            consultation_fee=900.0, payment_status="Paid", video_room_id="medth-demo-cardio01",
        )
        a2 = Appointment(
            hospital_id=hosp_a.id, department_id=da_neuro.id, doctor_id=d2.id, patient_id=p1.id,
            appointment_date=tomorrow_str, slot_time="11:30", appointment_type="offline",
            status="Scheduled", reason="MRI follow-up evaluation",
            consultation_fee=1200.0, payment_status="Pending",
        )
        db.add_all([a1, a2])
        db.flush()

        cons1 = Consultation(
            appointment_id=a1.id, hospital_id=hosp_a.id, doctor_id=d1.id, patient_id=p1.id,
            mode="video_demo", chief_complaint="Elevated evening blood pressure",
            clinical_notes="Patient advised strict daily Telmisartan adherence and salt restriction. Monitor home BP twice daily.",
            follow_up_notes="Review Echo + lipid panel next visit", next_follow_up_date=(datetime.now(timezone.utc) + timedelta(days=7)).strftime("%Y-%m-%d"),
            routing_destination="checkup",
            chat_messages_json=json.dumps([
                {"sender_role": "patient", "sender_name": "Riya Dasgupta", "text": "Good morning Doctor, I uploaded my CBC and MRI reports to the Vault.", "timestamp": utcnow().isoformat()},
                {"sender_role": "doctor", "sender_name": "Dr. Arjun Mukherjee", "text": "Thank you, I can see both consented records. Let's review your BP chart together.", "timestamp": utcnow().isoformat()},
            ]),
        )
        db.add(cons1)
        db.flush()

        rx1 = Prescription(
            hospital_id=hosp_a.id, doctor_id=d1.id, patient_id=p1.id, consultation_id=cons1.id,
            rx_reference="RX-MED884", diagnosis_summary="Stage 1 Hypertension & Dyslipidemia",
            instructions="Continue antihypertensive daily at 08:00. Repeat lipid profile in 6 weeks.",
            current_version=2, routed_to="checkup", vault_document_id=vdoc_lab.id,
        )
        db.add(rx1)
        db.flush()
        db.add_all([
            PrescriptionVersion(
                prescription_id=rx1.id, version_number=1,
                items_json=json.dumps([{"medicine_name": "Telmisartan 40mg", "dosage": "1 tab", "frequency": "Once daily", "duration_days": 30}]),
                instructions="Start Telmisartan 40mg daily after breakfast.", change_note="Initial Rx", created_by_user_id=u_doc1.id,
            ),
            PrescriptionVersion(
                prescription_id=rx1.id, version_number=2,
                items_json=json.dumps([
                    {"medicine_name": "Telmisartan 40mg", "dosage": "1 tab", "frequency": "Once daily", "duration_days": 30},
                    {"medicine_name": "Atorvastatin 10mg", "dosage": "1 tab", "frequency": "Nightly", "duration_days": 30},
                ]),
                instructions="Added Atorvastatin 10mg nightly based on LDL 142 mg/dL.", change_note="Added statin after lab review", created_by_user_id=u_doc1.id,
            ),
        ])

        op1 = OperationRecord(
            hospital_id=hosp_a.id, doctor_id=d2.id, patient_id=p1.id, prescription_id=rx1.id,
            procedure_name="Arthroscopic Diagnostic Evaluation", operation_date=(datetime.now(timezone.utc) - timedelta(days=10)).strftime("%Y-%m-%d"),
            discharge_date=(datetime.now(timezone.utc) - timedelta(days=8)).strftime("%Y-%m-%d"),
            status="Completed Successfully", ot_room="OT-02", notes="Uneventful procedure; stable vitals on discharge.",
        )
        db.add(op1)
        db.flush()
        db.add_all([
            FollowUpRecord(hospital_id=hosp_a.id, doctor_id=d2.id, patient_id=p1.id, operation_id=op1.id, scheduled_date=(datetime.now(timezone.utc) - timedelta(days=3)).strftime("%Y-%m-%d"), milestone_title="Dressing & Wound Check", status="completed"),
            FollowUpRecord(hospital_id=hosp_a.id, doctor_id=d2.id, patient_id=p1.id, operation_id=op1.id, scheduled_date=(datetime.now(timezone.utc) + timedelta(days=4)).strftime("%Y-%m-%d"), milestone_title="Suture & Neuro Review", status="upcoming"),
            FollowUpRecord(hospital_id=hosp_a.id, doctor_id=d1.id, patient_id=p1.id, scheduled_date=(datetime.now(timezone.utc) + timedelta(days=14)).strftime("%Y-%m-%d"), milestone_title="Echo & BP Follow-Up", status="upcoming"),
        ])

        # 14. Medications + Adherence (including RED missed doses & 24h unreceived reminder!)
        m1 = Medication(
            patient_id=p1.id, prescription_id=rx1.id, prescribing_doctor_id=d1.id,
            medicine_name="Telmisartan 40mg", dosage="1 Tablet", frequency="Once daily (08:00)",
            duration_days=30, prescription_ref="RX-MED884", received_status="received",
            prescribed_at=utcnow() - timedelta(days=6), received_at=utcnow() - timedelta(days=5),
        )
        m2 = Medication(
            patient_id=p1.id, prescription_id=rx1.id, prescribing_doctor_id=d1.id,
            medicine_name="Atorvastatin 10mg", dosage="1 Tablet", frequency="Nightly (21:30)",
            duration_days=30, prescription_ref="RX-MED884", received_status="pending_purchase",
            prescribed_at=utcnow() - timedelta(hours=30),  # Triggers 24h unreceived alert!
        )
        db.add_all([m1, m2])
        db.flush()
        db.add_all([
            MedicationSchedule(medication_id=m1.id, scheduled_time="08:00", meal_relation="After breakfast"),
            MedicationSchedule(medication_id=m2.id, scheduled_time="21:30", meal_relation="After dinner"),
            MedicationAdherenceLog(medication_id=m1.id, patient_id=p1.id, scheduled_for=utcnow() - timedelta(days=4), status="Taken", note="On time"),
            MedicationAdherenceLog(medication_id=m1.id, patient_id=p1.id, scheduled_for=utcnow() - timedelta(days=3), status="Missed", note="Travelling"),
            MedicationAdherenceLog(medication_id=m1.id, patient_id=p1.id, scheduled_for=utcnow() - timedelta(days=2), status="Taken"),
            MedicationAdherenceLog(medication_id=m1.id, patient_id=p1.id, scheduled_for=utcnow() - timedelta(days=1), status="Missed", note="Forgot morning dose"),
        ])

        # 15. Pharmacy Inventory & Demo Stock Enquiry
        inv_items = [
            PharmacyInventory(pharmacy_id=ph1.id, medicine_name="Telmisartan 40mg", brand_name="Telma 40", generic_name="Telmisartan", strength="40mg", category="Cardiology", unit_price=145.0, stock_quantity=120, requires_prescription=True),
            PharmacyInventory(pharmacy_id=ph1.id, medicine_name="Atorvastatin 10mg", brand_name="Atorva 10", generic_name="Atorvastatin", strength="10mg", category="Cardiology", unit_price=98.0, stock_quantity=85, requires_prescription=True),
            PharmacyInventory(pharmacy_id=ph1.id, medicine_name="Paracetamol 650mg", brand_name="Dolo 650", generic_name="Paracetamol", strength="650mg", category="General", unit_price=32.0, stock_quantity=300, requires_prescription=False),
            PharmacyInventory(pharmacy_id=ph1.id, medicine_name="Vitamin D3 60000 IU", brand_name="Uprise-D3", generic_name="Cholecalciferol", strength="60K IU", category="Wellness", unit_price=125.0, stock_quantity=60, requires_prescription=False),
            PharmacyInventory(pharmacy_id=ph2.id, medicine_name="Atorvastatin 10mg", brand_name="Lipitor Gen", generic_name="Atorvastatin", strength="10mg", category="Cardiology", unit_price=92.0, stock_quantity=40, requires_prescription=True),
            PharmacyInventory(pharmacy_id=ph2.id, medicine_name="Metformin 500mg", brand_name="Glycomet 500", generic_name="Metformin", strength="500mg", category="Diabetes", unit_price=48.0, stock_quantity=150, requires_prescription=True),
        ]
        db.add_all(inv_items)
        db.flush()

        db.add(
            StockEnquiry(
                patient_id=p1.id, pharmacy_id=ph1.id,
                requested_items_json=json.dumps(["Atorvastatin 10mg"]),
                area_filter="Salt Lake", status="responded", quoted_total=98.0,
                availability_summary="In stock: Atorvastatin 10mg (₹98) — Salt Lake pickup ready",
                responded_at=utcnow() - timedelta(hours=2),
            )
        )

        # 16. Payments covering ALL 5 lifecycle statuses
        db.add_all([
            Payment(reference_type="appointment", reference_id=a1.id, hospital_id=hosp_a.id, patient_id=p1.id, amount=900.0, status="Paid", description="Online Cardiology Consultation (Simulated Escrow)", receipt_number="REC-DEMO-1001"),
            Payment(reference_type="appointment", reference_id=a2.id, hospital_id=hosp_a.id, patient_id=p1.id, amount=1200.0, status="Pending", description="Neurology MRI Follow-up", receipt_number="REC-DEMO-1002"),
            Payment(reference_type="procedure", reference_id=op1.id, hospital_id=hosp_a.id, patient_id=p1.id, amount=18500.0, status="Unpaid", description="OT Co-pay Balance", receipt_number="REC-DEMO-1003"),
            Payment(reference_type="appointment", reference_id="ref-demo-1", hospital_id=hosp_a.id, patient_id=p1.id, amount=750.0, status="Refund Initiated", description="Cancelled Ortho Slot", receipt_number="REC-DEMO-1004"),
            Payment(reference_type="appointment", reference_id="ref-demo-2", hospital_id=hosp_b.id, patient_id=p2.id, amount=1100.0, status="Refunded", description="Hospital B Cancelled Slot (Tenant Isolated)", receipt_number="REC-B-9001"),
        ])

        # 17. Active Hospital A -> Hospital B Referral awaiting patient consent!
        db.add(
            Referral(
                patient_id=p1.id, referring_hospital_id=hosp_a.id, receiving_hospital_id=hosp_b.id,
                referring_doctor_id=d1.id, receiving_doctor_id=d2.id,
                reason="Specialized Neuro-Cardiac second opinion & advanced imaging review",
                selected_document_ids_json=json.dumps([vdoc_mri.id, vdoc_lab.id]),
                status="Pending Patient Consent",
                referral_date=today_str,
            )
        )

        # 18. Notifications & Initial Audit Log
        db.add_all([
            Notification(user_id=u_pat1.id, category="medication", title="24h Unreceived Medicine Reminder", message="Atorvastatin 10mg (RX-MED884) hasn't been marked received yet. Check availability in My Store.", action_route="/pharmacy"),
            Notification(user_id=u_pat1.id, category="referral", title="Referral Awaiting Consent", message="Apollo East initiated a referral to Beacon Heart & Neuro Institute. Select records to authorize.", action_route="/patient/consent"),
            Notification(user_id=u_doc1.id, category="diagnostic", title="Red-Flag MRI Annotation Added", message="Dr. Meera Chatterjee flagged Riya Dasgupta's Brain MRI for urgent follow-up.", action_route="/doctor/lab-viewer"),
            AuditLog(action="system.seed_initialized", entity_type="platform", actor_role="developer_ops", metadata_json=json.dumps({"synthetic_only": True, "blueprint_version": "2.2"})),
        ])

        db.commit()
        print("MEDth synthetic demo database seeded successfully.")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
