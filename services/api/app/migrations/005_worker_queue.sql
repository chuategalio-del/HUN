CREATE TABLE IF NOT EXISTS hun_task_outbox (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    task_id UUID NOT NULL REFERENCES hun_tasks(id) ON DELETE RESTRICT,
    event_type TEXT NOT NULL DEFAULT 'task.created' CHECK (event_type = 'task.created'),
    published_at TIMESTAMPTZ,
    attempts INTEGER NOT NULL DEFAULT 0 CHECK (attempts >= 0),
    last_error TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_hun_task_outbox_pending
    ON hun_task_outbox(id) WHERE published_at IS NULL;

CREATE TABLE IF NOT EXISTS hun_worker_receipts (
    message_id TEXT PRIMARY KEY,
    outbox_id BIGINT NOT NULL UNIQUE REFERENCES hun_task_outbox(id) ON DELETE RESTRICT,
    task_id UUID NOT NULL REFERENCES hun_tasks(id) ON DELETE RESTRICT,
    worker_id TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('accepted','rejected')),
    detail TEXT NOT NULL DEFAULT '',
    received_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_hun_worker_receipts_task
    ON hun_worker_receipts(task_id, received_at DESC);
