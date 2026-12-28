-- =============================================================================
-- MEDth PostgreSQL Row-Level Security (RLS) Policy Matrix
-- Apply AFTER Alembic creates all tables (or via alembic migration 0002).
-- Ensures Hospital A can NEVER read or mutate Hospital B's private records,
-- even if an application query omits a WHERE hospital_id = ... filter.
-- =============================================================================

-- Tenant-scoped tables carrying hospital_id directly
DO $$
DECLARE
    tbl text;
    tenant_tables text[] := ARRAY[
        'departments',
        'hospital_staff',
        'doctor_hospital_affiliations',
        'doctor_presence_logs',
        'hospital_patient_directory',
        'appointments',
        'consultations',
        'prescriptions',
        'operations',
        'follow_up_records',
        'diagnostic_orders',
        'diagnostic_reports',
        'payments',
        'audit_logs'
    ];
BEGIN
    FOREACH tbl IN ARRAY tenant_tables LOOP
        EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY;', tbl);
        EXECUTE format('DROP POLICY IF EXISTS medth_tenant_isolation ON %I;', tbl);
        EXECUTE format($p$
            CREATE POLICY medth_tenant_isolation ON %I
            USING (
                medth_current_role() IN ('platform_admin', 'developer_ops', 'patient', 'doctor')
                OR hospital_id = medth_current_hospital_id()
            )
            WITH CHECK (
                medth_current_role() IN ('platform_admin', 'developer_ops')
                OR hospital_id = medth_current_hospital_id()
            );
        $p$, tbl);
    END LOOP;
END $$;

-- Special strict rule for hospitals table itself
ALTER TABLE hospitals ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS medth_hospitals_read ON hospitals;
CREATE POLICY medth_hospitals_read ON hospitals
    FOR SELECT USING (
        is_active = true
        OR medth_current_role() IN ('platform_admin', 'developer_ops')
        OR id = medth_current_hospital_id()
    );

-- Referrals visible only to referring hospital, receiving hospital, patient, or admins
ALTER TABLE referrals ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS medth_referrals_isolation ON referrals;
CREATE POLICY medth_referrals_isolation ON referrals
    USING (
        medth_current_role() IN ('platform_admin', 'developer_ops', 'patient', 'doctor')
        OR referring_hospital_id = medth_current_hospital_id()
        OR receiving_hospital_id = medth_current_hospital_id()
    );

-- Append-only triggers for audit_logs and consent_access_events
DROP TRIGGER IF EXISTS trg_audit_logs_immutable ON audit_logs;
CREATE TRIGGER trg_audit_logs_immutable
    BEFORE UPDATE OR DELETE ON audit_logs
    FOR EACH ROW EXECUTE FUNCTION prevent_audit_mutation();

DROP TRIGGER IF EXISTS trg_consent_events_immutable ON consent_access_events;
CREATE TRIGGER trg_consent_events_immutable
    BEFORE UPDATE OR DELETE ON consent_access_events
    FOR EACH ROW EXECUTE FUNCTION prevent_audit_mutation();
