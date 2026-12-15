"""Founder-managed AI workspace registry and text artifact store.

Agent identities and autonomous writes are intentionally not enabled yet.
All routes require a verified Founder session.
"""
import hashlib
import os
from uuid import UUID

import psycopg
from fastapi import APIRouter, HTTPException, Request, status
from pydantic import BaseModel, Field
from psycopg.rows import dict_row

router = APIRouter(prefix="/v1/workspaces", tags=["ai-workspace"])

def _connect():
    dsn = os.environ.get("DATABASE_URL", "").replace("postgresql+psycopg://", "postgresql://", 1)
    if not dsn:
        raise HTTPException(status_code=503, detail="Workspace database is not configured")
    return psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5)

def _require_founder(request: Request) -> str:
    token = request.cookies.get("hun_founder_session")
    if not token:
        raise HTTPException(status_code=401, detail="Founder authentication required")
    digest = hashlib.sha256(token.encode()).hexdigest()
    with _connect() as conn:
        row = conn.execute(
            """SELECT u.email FROM hun_sessions s JOIN hun_users u ON u.id=s.user_id
               WHERE s.token_hash=%s AND s.expires_at>now()
                 AND u.is_active=true AND u.role='founder'""",
            (digest,),
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=401, detail="Founder authentication required")
    return row["email"]

class WorkspaceInput(BaseModel):
    title: str = Field(min_length=2, max_length=160)
    agent_role: str
    task_id: UUID | None = None
    description: str = Field(default="", max_length=4000)

class ArtifactInput(BaseModel):
    kind: str = Field(pattern="^(note|code|result|reference|plan)$")
    title: str = Field(min_length=1, max_length=200)
    content: str = Field(min_length=1, max_length=200000)

VALID_ROLES = {
    "ai_core", "ai_code", "ai_design", "ai_server", "ai_research",
    "ai_security", "ai_test", "ai_business", "ai_data",
}

@router.post("", status_code=status.HTTP_201_CREATED)
def create_workspace(payload: WorkspaceInput, request: Request):
    founder = _require_founder(request)
    if payload.agent_role not in VALID_ROLES:
        raise HTTPException(status_code=422, detail="Unknown AI role")
    with _connect() as conn:
        if payload.task_id is not None:
            exists = conn.execute("SELECT 1 FROM hun_tasks WHERE id=%s", (payload.task_id,)).fetchone()
            if exists is None:
                raise HTTPException(status_code=404, detail="Task not found")
        row = conn.execute(
            """INSERT INTO hun_workspaces(title, agent_role, task_id, description, created_by)
               VALUES (%s,%s,%s,%s,%s)
               RETURNING id, title, agent_role, task_id, description, status, created_at, updated_at""",
            (payload.title, payload.agent_role, payload.task_id, payload.description, founder),
        ).fetchone()
    return row

@router.get("")
def list_workspaces(request: Request, limit: int = 50, offset: int = 0):
    _require_founder(request)
    if not 1 <= limit <= 100 or offset < 0:
        raise HTTPException(status_code=422, detail="Invalid pagination")
    with _connect() as conn:
        rows = conn.execute(
            """SELECT w.id, w.title, w.agent_role, w.task_id, w.description, w.status,
                      w.created_at, w.updated_at, count(a.id)::int AS artifact_count
               FROM hun_workspaces w LEFT JOIN hun_workspace_artifacts a ON a.workspace_id=w.id
               GROUP BY w.id ORDER BY w.updated_at DESC LIMIT %s OFFSET %s""",
            (limit, offset),
        ).fetchall()
    return {"items": rows, "limit": limit, "offset": offset}

@router.get("/{workspace_id}")
def get_workspace(workspace_id: UUID, request: Request):
    _require_founder(request)
    with _connect() as conn:
        workspace = conn.execute(
            """SELECT id, title, agent_role, task_id, description, status, created_at, updated_at
               FROM hun_workspaces WHERE id=%s""",
            (workspace_id,),
        ).fetchone()
        if workspace is None:
            raise HTTPException(status_code=404, detail="Workspace not found")
        artifacts = conn.execute(
            """SELECT id, kind, title, content, created_at
               FROM hun_workspace_artifacts WHERE workspace_id=%s ORDER BY created_at""",
            (workspace_id,),
        ).fetchall()
    return {"workspace": workspace, "artifacts": artifacts}

@router.post("/{workspace_id}/artifacts", status_code=status.HTTP_201_CREATED)
def add_artifact(workspace_id: UUID, payload: ArtifactInput, request: Request):
    founder = _require_founder(request)
    with _connect() as conn:
        exists = conn.execute("SELECT 1 FROM hun_workspaces WHERE id=%s", (workspace_id,)).fetchone()
        if exists is None:
            raise HTTPException(status_code=404, detail="Workspace not found")
        row = conn.execute(
            """INSERT INTO hun_workspace_artifacts(workspace_id, kind, title, content, created_by)
               VALUES (%s,%s,%s,%s,%s)
               RETURNING id, workspace_id, kind, title, content, created_at""",
            (workspace_id, payload.kind, payload.title, payload.content, founder),
        ).fetchone()
        conn.execute("UPDATE hun_workspaces SET updated_at=now() WHERE id=%s", (workspace_id,))
    return row
