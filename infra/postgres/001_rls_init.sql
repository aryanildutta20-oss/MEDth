-- =============================================================================
-- MEDth PostgreSQL Row-Level Security (RLS) & Audit Immutability Bootstrap
-- Run automatically on Postgres container init and mirrored in Alembic migrations.
--
-- Tenant Context Variables set per-transaction by FastAPI middleware/dependency:
--   SET LOCAL app.current_hospital_id = '<uuid>';
--   SET LOCAL app.current_user_id     = '<uuid>';
--   SET LOCAL app.current_role        = 'hospital_admin|doctor|patient|pharmacist|platform_admin|developer_ops';
-- =============================================================================

CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- Helper functions returning NULL safely when session vars are unset
CREATE OR REPLACE FUNCTION medth_current_hospital_id() RETURNS text AS $$
BEGIN
    RETURN NULLIF(current_setting('app.current_hospital_id', true), '');
END;
$$ LANGUAGE plpgsql STABLE;

CREATE OR REPLACE FUNCTION medth_current_role() RETURNS text AS $$
BEGIN
    RETURN NULLIF(current_setting('app.current_role', true), '');
END;
$$ LANGUAGE plpgsql STABLE;

CREATE OR REPLACE FUNCTION medth_current_user_id() RETURNS text AS $$
BEGIN
    RETURN NULLIF(current_setting('app.current_user_id', true), '');
END;
$$ LANGUAGE plpgsql STABLE;

-- Prevent UPDATE/DELETE on append-only audit logs
CREATE OR REPLACE FUNCTION prevent_audit_mutation() RETURNS trigger AS $$
BEGIN
    RAISE EXCEPTION 'MEDth security invariant: audit_logs and consent_access_events are append-only';
END;
$$ LANGUAGE plpgsql;

-- Note: Per-table RLS ENABLE/FORCE and CREATE POLICY statements are generated
-- in backend/alembic/versions/0002_postgres_rls.sql once tables are created by
-- SQLAlchemy/Alembic. See docs/DATABASE.md for the exact policy matrix.
