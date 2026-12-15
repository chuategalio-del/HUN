CREATE TABLE IF NOT EXISTS hun_workspaces (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    title TEXT NOT NULL CHECK (length(title) BETWEEN 2 AND 160),
    agent_role TEXT NOT NULL CHECK (agent_role IN (
        'ai_core','ai_code','ai_design','ai_server','ai_research',
        'ai_security','ai_test','ai_business','ai_data'
    )),
    task_id UUID REFERENCES hun_tasks(id) ON DELETE RESTRICT,
    description TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active','paused','archived')),
    created_by TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_hun_workspaces_role_updated
    ON hun_workspaces(agent_role, updated_at DESC);
CREATE INDEX IF NOT EXISTS idx_hun_workspaces_task
    ON hun_workspaces(task_id) WHERE task_id IS NOT NULL;

CREATE TABLE IF NOT EXISTS hun_workspace_artifacts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    workspace_id UUID NOT NULL REFERENCES hun_workspaces(id) ON DELETE RESTRICT,
    kind TEXT NOT NULL CHECK (kind IN ('note','code','result','reference','plan')),
    title TEXT NOT NULL CHECK (length(title) BETWEEN 1 AND 200),
    content TEXT NOT NULL CHECK (length(content) BETWEEN 1 AND 200000),
    created_by TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_hun_workspace_artifacts_created
    ON hun_workspace_artifacts(workspace_id, created_at);
