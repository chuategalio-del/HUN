CREATE TABLE IF NOT EXISTS hun_tasks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    goal TEXT NOT NULL CHECK (length(goal) BETWEEN 3 AND 4000),
    priority SMALLINT NOT NULL DEFAULT 50 CHECK (priority BETWEEN 1 AND 100),
    status TEXT NOT NULL CHECK (status IN ('queued','planned','running','review','succeeded','failed','cancelled')),
    assigned_role TEXT NOT NULL CHECK (assigned_role IN (
        'ai_core','ai_code','ai_design','ai_server','ai_research',
        'ai_security','ai_test','ai_business','ai_data'
    )),
    required_capability TEXT NOT NULL,
    plan_rationale TEXT NOT NULL,
    created_by TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_hun_tasks_queue ON hun_tasks(status, priority DESC, created_at);
CREATE TABLE IF NOT EXISTS hun_task_events (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    task_id UUID NOT NULL REFERENCES hun_tasks(id) ON DELETE RESTRICT,
    actor TEXT NOT NULL,
    from_status TEXT,
    to_status TEXT NOT NULL,
    note TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_hun_task_events_task ON hun_task_events(task_id, created_at);
