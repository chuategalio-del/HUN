-- HUN Access Control v1. No AI principal is provisioned by this migration.
CREATE TABLE IF NOT EXISTS hun_principals (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    principal_key TEXT NOT NULL UNIQUE,
    role TEXT NOT NULL CHECK (role IN (
        'founder', 'ai_core', 'ai_code', 'ai_design', 'ai_server',
        'ai_research', 'ai_security', 'ai_test', 'ai_business', 'ai_data'
    )),
    display_name TEXT NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS hun_access_audit (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    principal_key TEXT NOT NULL,
    action TEXT NOT NULL,
    resource TEXT,
    decision TEXT NOT NULL CHECK (decision IN ('allow', 'deny', 'approval_required')),
    reason TEXT NOT NULL,
    request_id TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_hun_access_audit_created_at ON hun_access_audit(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_hun_access_audit_principal ON hun_access_audit(principal_key, created_at DESC);
CREATE OR REPLACE FUNCTION hun_prevent_access_audit_mutation()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'HUN access audit records are append-only';
END;
$$;
DROP TRIGGER IF EXISTS trg_hun_access_audit_immutable ON hun_access_audit;
CREATE TRIGGER trg_hun_access_audit_immutable
BEFORE UPDATE OR DELETE ON hun_access_audit
FOR EACH ROW EXECUTE FUNCTION hun_prevent_access_audit_mutation();
