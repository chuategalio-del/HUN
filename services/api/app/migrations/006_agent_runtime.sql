ALTER TABLE hun_principals
    ADD COLUMN IF NOT EXISTS token_hash TEXT UNIQUE,
    ADD COLUMN IF NOT EXISTS token_created_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS last_seen_at TIMESTAMPTZ;

CREATE TABLE IF NOT EXISTS hun_agent_runtime_audit (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    principal_key TEXT NOT NULL REFERENCES hun_principals(principal_key),
    action TEXT NOT NULL,
    resource TEXT,
    decision TEXT NOT NULL CHECK (decision IN ('allow','deny')),
    reason TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_hun_agent_runtime_audit_principal
    ON hun_agent_runtime_audit(principal_key, created_at DESC);
CREATE OR REPLACE FUNCTION hun_prevent_agent_runtime_audit_mutation()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'HUN agent runtime audit records are append-only';
END;
$$;
DROP TRIGGER IF EXISTS trg_hun_agent_runtime_audit_immutable ON hun_agent_runtime_audit;
CREATE TRIGGER trg_hun_agent_runtime_audit_immutable
BEFORE UPDATE OR DELETE ON hun_agent_runtime_audit
FOR EACH ROW EXECUTE FUNCTION hun_prevent_agent_runtime_audit_mutation();
