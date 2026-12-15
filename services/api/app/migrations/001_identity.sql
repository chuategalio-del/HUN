CREATE TABLE IF NOT EXISTS hun_users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('founder')),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS hun_sessions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES hun_users(id) ON DELETE CASCADE,
    token_hash CHAR(64) NOT NULL UNIQUE,
    expires_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_hun_sessions_user_id ON hun_sessions(user_id);
CREATE INDEX IF NOT EXISTS idx_hun_sessions_expires_at ON hun_sessions(expires_at);

CREATE OR REPLACE FUNCTION hun_reject_non_founder_role()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.role <> 'founder' THEN
        RAISE EXCEPTION 'Only Founder identities are enabled in HUN Identity v1';
    END IF;
    NEW.updated_at = now();
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_hun_users_updated_at ON hun_users;
CREATE TRIGGER trg_hun_users_updated_at
BEFORE UPDATE ON hun_users
FOR EACH ROW EXECUTE FUNCTION hun_reject_non_founder_role();
