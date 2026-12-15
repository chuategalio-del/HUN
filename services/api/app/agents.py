"""HUN Agent Runtime identity and task-claim API.

Agent credentials are opaque, stored only as SHA-256 digests, and shown once.
This module does not execute arbitrary code or call external model providers.
"""
import hashlib
import os
import secrets
from uuid import UUID

import psycopg
from fastapi import APIRouter, Header, HTTPException, Request, status
from pydantic import BaseModel, Field
from psycopg.rows import dict_row

from app.access_control import evaluate

router = APIRouter(prefix="/v1/agents", tags=["agent-runtime"])
ROLES = {"ai_core","ai_code","ai_design","ai_server","ai_research","ai_security","ai_test","ai_business","ai_data"}

def _connect():
    dsn = os.environ.get("DATABASE_URL", "").replace("postgresql+psycopg://", "postgresql://", 1)
    if not dsn:
        raise HTTPException(status_code=503, detail="Agent database is not configured")
    return psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5)

def _founder(request: Request) -> str:
    origin = request.headers.get("origin")
    allowed = {x.strip() for x in os.environ.get("HUN_ALLOWED_ORIGINS", "http://localhost:3000").split(",") if x.strip()}
    if origin not in allowed:
        raise HTTPException(status_code=403, detail="Untrusted request origin")
    token = request.cookies.get("hun_founder_session")
    if not token:
        raise HTTPException(status_code=401, detail="Founder authentication required")
    digest = hashlib.sha256(token.encode()).hexdigest()
    with _connect() as conn:
        row = conn.execute(
            """SELECT u.email FROM hun_sessions s JOIN hun_users u ON u.id=s.user_id
               WHERE s.token_hash=%s AND s.expires_at>now()
                 AND u.is_active=true AND u.role='founder'""", (digest,)
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=401, detail="Founder authentication required")
    return row["email"]

def _agent(authorization: str | None):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Agent bearer token required")
    raw = authorization[7:].strip()
    if len(raw) < 32 or len(raw) > 256:
        raise HTTPException(status_code=401, detail="Invalid agent credential")
    digest = hashlib.sha256(raw.encode()).hexdigest()
    with _connect() as conn:
        row = conn.execute(
            """SELECT principal_key, role, display_name FROM hun_principals
               WHERE token_hash=%s AND is_active=true""", (digest,)
        ).fetchone()
        if row is not None:
            conn.execute("UPDATE hun_principals SET last_seen_at=now() WHERE principal_key=%s", (row["principal_key"],))
    if row is None:
        raise HTTPException(status_code=401, detail="Invalid or inactive agent credential")
    return row

class AgentArtifactInput(BaseModel):
    kind: str = Field(pattern="^(result|plan|note|reference)$")
    title: str = Field(min_length=1, max_length=200)
    content: str = Field(min_length=1, max_length=200000)

class ProvisionInput(BaseModel):
    principal_key: str = Field(pattern="^[a-z][a-z0-9_-]{2,63}$")
    role: str
    display_name: str = Field(min_length=2, max_length=120)

@router.post("/provision", status_code=status.HTTP_201_CREATED)
def provision(payload: ProvisionInput, request: Request):
    founder = _founder(request)
    if payload.role not in ROLES:
        raise HTTPException(status_code=422, detail="Unknown AI role")
    secret = "hun_agent_" + secrets.token_urlsafe(40)
    digest = hashlib.sha256(secret.encode()).hexdigest()
    with _connect() as conn:
        existing = conn.execute("SELECT is_active FROM hun_principals WHERE principal_key=%s", (payload.principal_key,)).fetchone()
        if existing is not None:
            raise HTTPException(status_code=409, detail="Principal key already exists; rotate or revoke through a dedicated control workflow.")
        conn.execute(
            """INSERT INTO hun_principals(principal_key, role, display_name, is_active, token_hash, token_created_at)
               VALUES (%s,%s,%s,true,%s,now())""",
            (payload.principal_key, payload.role, payload.display_name, digest),
        )
        conn.execute(
            """INSERT INTO hun_agent_runtime_audit(principal_key, action, resource, decision, reason)
               VALUES (%s,'agent.provision',%s,'allow',%s)""",
            (payload.principal_key, payload.role, "Provisioned by Founder " + founder),
        )
    return {"principal_key": payload.principal_key, "role": payload.role, "display_name": payload.display_name, "token": secret, "warning": "Copy this credential now. It cannot be retrieved again."}

@router.get("/me")
def whoami(authorization: str | None = Header(default=None)):
    agent = _agent(authorization)
    return {"principal_key": agent["principal_key"], "role": agent["role"], "display_name": agent["display_name"]}

@router.get("/tasks/available")
def available_tasks(authorization: str | None = Header(default=None), limit: int = 20):
    agent = _agent(authorization)
    if not 1 <= limit <= 50:
        raise HTTPException(status_code=422, detail="Invalid limit")
    decision = evaluate(agent["role"], "work.read")
    if not decision.allowed:
        raise HTTPException(status_code=403, detail=decision.reason)
    with _connect() as conn:
        rows = conn.execute(
            """SELECT id, goal, priority, status, assigned_role, required_capability, plan_rationale, created_at
               FROM hun_tasks WHERE status='queued' AND assigned_role=%s
               ORDER BY priority DESC, created_at LIMIT %s""",
            (agent["role"], limit),
        ).fetchall()
        conn.execute(
            """INSERT INTO hun_agent_runtime_audit(principal_key, action, resource, decision, reason)
               VALUES (%s,'task.list',NULL,'allow','Listed queued tasks assigned to this role.')""",
            (agent["principal_key"],),
        )
    return {"items": rows}

@router.post("/tasks/{task_id}/claim")
def claim_task(task_id: UUID, authorization: str | None = Header(default=None)):
    agent = _agent(authorization)
    denied = False
    updated = None
    with _connect() as conn:
        row = conn.execute(
            """SELECT id, goal, status, assigned_role, required_capability
               FROM hun_tasks WHERE id=%s FOR UPDATE""", (task_id,)
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Task not found")
        decision = evaluate(agent["role"], "work.read")
        if not decision.allowed or row["assigned_role"] != agent["role"] or row["status"] != "queued":
            conn.execute(
                """INSERT INTO hun_agent_runtime_audit(principal_key, action, resource, decision, reason)
                   VALUES (%s,'task.claim',%s,'deny','Task is not queued for this principal role.')""",
                (agent["principal_key"], str(task_id)),
            )
            denied = True
        else:
            conn.execute(
                "UPDATE hun_tasks SET status='planned', updated_at=now() WHERE id=%s",
                (task_id,),
            )
            conn.execute(
                """INSERT INTO hun_task_events(task_id, actor, from_status, to_status, note)
                   VALUES (%s,%s,'queued','planned','Role-matched agent claimed the queued task.')""",
                (task_id, agent["principal_key"]),
            )
            updated = conn.execute(
                """UPDATE hun_tasks SET status='running', updated_at=now()
                   WHERE id=%s RETURNING id, goal, status, assigned_role, required_capability""",
                (task_id,),
            ).fetchone()
            conn.execute(
                """INSERT INTO hun_task_events(task_id, actor, from_status, to_status, note)
                   VALUES (%s,%s,'planned','running','Agent began work after claiming the task.')""",
                (task_id, agent["principal_key"]),
            )
            conn.execute(
                """INSERT INTO hun_agent_runtime_audit(principal_key, action, resource, decision, reason)
                   VALUES (%s,'task.claim',%s,'allow','Role-matched task claimed.')""",
                (agent["principal_key"], str(task_id)),
            )
    if denied:
        raise HTTPException(status_code=403, detail="Task is not available to this agent")
    return updated

@router.get("/tasks/{task_id}")
def read_task(task_id: UUID, authorization: str | None = Header(default=None)):
    agent = _agent(authorization)
    decision = evaluate(agent["role"], "work.read")
    if not decision.allowed:
        raise HTTPException(status_code=403, detail=decision.reason)
    with _connect() as conn:
        row = conn.execute(
            """SELECT id, goal, status, assigned_role, required_capability, plan_rationale, created_at, updated_at
               FROM hun_tasks WHERE id=%s AND assigned_role=%s""",
            (task_id, agent["role"]),
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Task not found")
        conn.execute(
            """INSERT INTO hun_agent_runtime_audit(principal_key, action, resource, decision, reason)
               VALUES (%s,'task.read',%s,'allow','Read role-assigned task.')""",
            (agent["principal_key"], str(task_id)),
        )
    return row

@router.post("/{principal_key}/rotate")
def rotate_credential(principal_key: str, request: Request):
    founder = _founder(request)
    secret = "hun_agent_" + secrets.token_urlsafe(40)
    digest = hashlib.sha256(secret.encode()).hexdigest()
    with _connect() as conn:
        row = conn.execute(
            "SELECT role FROM hun_principals WHERE principal_key=%s AND is_active=true",
            (principal_key,),
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Active agent principal not found")
        conn.execute(
            "UPDATE hun_principals SET token_hash=%s, token_created_at=now() WHERE principal_key=%s",
            (digest, principal_key),
        )
        conn.execute(
            """INSERT INTO hun_agent_runtime_audit(principal_key, action, resource, decision, reason)
               VALUES (%s,'agent.credential.rotate',%s,'allow',%s)""",
            (principal_key, row["role"], "Credential rotated by Founder " + founder),
        )
    return {"principal_key": principal_key, "token": secret, "warning": "Previous credential is invalid. Copy this credential now; it cannot be retrieved again."}

@router.post("/{principal_key}/revoke")
def revoke_agent(principal_key: str, request: Request):
    founder = _founder(request)
    with _connect() as conn:
        row = conn.execute(
            "SELECT role FROM hun_principals WHERE principal_key=%s AND is_active=true",
            (principal_key,),
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Active agent principal not found")
        conn.execute(
            "UPDATE hun_principals SET is_active=false, token_hash=NULL WHERE principal_key=%s",
            (principal_key,),
        )
        conn.execute(
            """INSERT INTO hun_agent_runtime_audit(principal_key, action, resource, decision, reason)
               VALUES (%s,'agent.revoke',%s,'allow',%s)""",
            (principal_key, row["role"], "Revoked by Founder " + founder),
        )
    return {"principal_key": principal_key, "status": "revoked"}

@router.post("/tasks/{task_id}/artifacts", status_code=status.HTTP_201_CREATED)
def submit_task_artifact(task_id: UUID, payload: AgentArtifactInput, authorization: str | None = Header(default=None)):
    agent = _agent(authorization)
    decision = evaluate(agent["role"], "work.submit")
    if not decision.allowed:
        raise HTTPException(status_code=403, detail=decision.reason)
    with _connect() as conn:
        task = conn.execute(
            """SELECT id, status FROM hun_tasks
               WHERE id=%s AND assigned_role=%s FOR UPDATE""",
            (task_id, agent["role"]),
        ).fetchone()
        if task is None:
            raise HTTPException(status_code=404, detail="Task not found for this agent")
        if task["status"] != "running":
            raise HTTPException(status_code=409, detail="Task must be running before submitting a result")
        workspace = conn.execute(
            """SELECT id FROM hun_workspaces
               WHERE task_id=%s AND agent_role=%s AND status='active'
               ORDER BY updated_at DESC LIMIT 1""",
            (task_id, agent["role"]),
        ).fetchone()
        if workspace is None:
            raise HTTPException(status_code=409, detail="No active workspace is linked to this task and role")
        artifact = conn.execute(
            """INSERT INTO hun_workspace_artifacts(workspace_id, kind, title, content, created_by)
               VALUES (%s,%s,%s,%s,%s)
               RETURNING id, workspace_id, kind, title, created_at""",
            (workspace["id"], payload.kind, payload.title, payload.content, agent["principal_key"]),
        ).fetchone()
        conn.execute("UPDATE hun_workspaces SET updated_at=now() WHERE id=%s", (workspace["id"],))
        conn.execute("UPDATE hun_tasks SET status='review', updated_at=now() WHERE id=%s", (task_id,))
        conn.execute(
            """INSERT INTO hun_task_events(task_id, actor, from_status, to_status, note)
               VALUES (%s,%s,'running','review','Agent submitted an artifact for Founder review.')""",
            (task_id, agent["principal_key"]),
        )
        conn.execute(
            """INSERT INTO hun_agent_runtime_audit(principal_key, action, resource, decision, reason)
               VALUES (%s,'work.submit',%s,'allow','Submitted bounded text artifact for Founder review.')""",
            (agent["principal_key"], str(task_id)),
        )
    return {"artifact": artifact, "task_status": "review"}
