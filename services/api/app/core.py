import hashlib
import os
from uuid import UUID

import psycopg
from fastapi import APIRouter, HTTPException, Request, status
from pydantic import BaseModel, Field
from psycopg.rows import dict_row

from app.core_engine import plan_task, transition

router = APIRouter(prefix="/v1/core", tags=["core"])

def _connect():
    dsn = os.environ.get("DATABASE_URL", "").replace("postgresql+psycopg://", "postgresql://", 1)
    if not dsn:
        raise HTTPException(status_code=503, detail="Core database is not configured")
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

class TaskInput(BaseModel):
    goal: str = Field(min_length=3, max_length=4000)
    priority: int = Field(default=50, ge=1, le=100)

class TransitionInput(BaseModel):
    status: str
    note: str | None = Field(default=None, max_length=2000)

@router.post("/tasks", status_code=status.HTTP_201_CREATED)
def create_task(payload: TaskInput, request: Request):
    founder = _require_founder(request)
    try:
        plan = plan_task(payload.goal)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    with _connect() as conn:
        row = conn.execute(
            """INSERT INTO hun_tasks
               (goal, priority, status, assigned_role, required_capability, plan_rationale, created_by)
               VALUES (%s,%s,'queued',%s,%s,%s,%s)
               RETURNING id, goal, priority, status, assigned_role, required_capability,
                         plan_rationale, created_at, updated_at""",
            (payload.goal, payload.priority, plan.specialist.value, plan.capability, plan.rationale, founder),
        ).fetchone()
        conn.execute(
            """INSERT INTO hun_task_events(task_id, actor, from_status, to_status, note)
               VALUES (%s,%s,NULL,'queued','Task created and placed in transactional outbox.')""",
            (row["id"], founder),
        )
        conn.execute("INSERT INTO hun_task_outbox(task_id) VALUES (%s)", (row["id"],))
    return row

@router.get("/tasks")
def list_tasks(request: Request, limit: int = 50, offset: int = 0):
    _require_founder(request)
    if not 1 <= limit <= 100 or offset < 0:
        raise HTTPException(status_code=422, detail="Invalid pagination.")
    with _connect() as conn:
        rows = conn.execute(
            """SELECT id, goal, priority, status, assigned_role, required_capability,
                      plan_rationale, created_at, updated_at
               FROM hun_tasks ORDER BY priority DESC, created_at DESC LIMIT %s OFFSET %s""",
            (limit, offset),
        ).fetchall()
    return {"items": rows, "limit": limit, "offset": offset}

@router.post("/tasks/{task_id}/transition")
def update_task(task_id: UUID, payload: TransitionInput, request: Request):
    founder = _require_founder(request)
    with _connect() as conn:
        row = conn.execute("SELECT status FROM hun_tasks WHERE id=%s FOR UPDATE", (task_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Task not found")
        try:
            next_status = transition(row["status"], payload.status)
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        updated = conn.execute(
            """UPDATE hun_tasks SET status=%s, updated_at=now()
               WHERE id=%s
               RETURNING id, goal, priority, status, assigned_role, required_capability, updated_at""",
            (next_status.value, task_id),
        ).fetchone()
        conn.execute(
            """INSERT INTO hun_task_events(task_id, actor, from_status, to_status, note)
               VALUES (%s,%s,%s,%s,%s)""",
            (task_id, founder, row["status"], next_status.value, payload.note),
        )
    return updated

@router.get("/tasks/{task_id}/queue")
def task_queue_status(task_id: UUID, request: Request):
    _require_founder(request)
    with _connect() as conn:
        task = conn.execute("SELECT id FROM hun_tasks WHERE id=%s", (task_id,)).fetchone()
        if task is None:
            raise HTTPException(status_code=404, detail="Task not found")
        outbox = conn.execute(
            """SELECT id, published_at, attempts, last_error, created_at
               FROM hun_task_outbox WHERE task_id=%s ORDER BY id DESC LIMIT 1""",
            (task_id,),
        ).fetchone()
        receipts = conn.execute(
            """SELECT message_id, worker_id, status, detail, received_at
               FROM hun_worker_receipts WHERE task_id=%s ORDER BY received_at DESC""",
            (task_id,),
        ).fetchall()
    return {"task_id": task_id, "outbox": outbox, "receipts": receipts}
