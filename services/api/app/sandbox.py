"""Role-scoped API for the isolated HUN sandbox."""
import json
import os
import socket
from uuid import UUID, uuid4

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field
from psycopg.rows import dict_row

from app.agents import _agent, _connect
from app.access_control import evaluate

router = APIRouter(prefix="/v1/sandbox", tags=["sandbox"])


class SandboxExecuteInput(BaseModel):
    task_id: UUID
    language: str = Field(default="python", pattern="^python$")
    code: str = Field(min_length=1, max_length=50_000)


def _call_runner(payload: dict) -> dict:
    path = os.environ.get("HUN_SANDBOX_SOCKET", "/run/hun-sandbox/runner.sock")
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
            client.settimeout(8)
            client.connect(path)
            client.sendall(json.dumps(payload).encode("utf-8") + b"\n")
            stream = client.makefile("rb")
            raw = stream.readline(100_000)
    except (OSError, TimeoutError) as exc:
        raise HTTPException(status_code=503, detail="Isolated sandbox is unavailable") from exc
    if not raw or len(raw) >= 40_000:
        raise HTTPException(status_code=502, detail="Invalid sandbox response")
    try:
        result = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=502, detail="Invalid sandbox response") from exc
    if result.get("error"):
        raise HTTPException(status_code=503, detail=result["error"])
    return result


@router.post("/execute")
def execute(payload: SandboxExecuteInput, authorization: str | None = Header(default=None)):
    agent = _agent(authorization)
    decision = evaluate(agent["role"], "sandbox.execute")
    if not decision.allowed:
        raise HTTPException(status_code=403, detail=decision.reason)

    with _connect() as conn:
        task = conn.execute(
            """SELECT id, status FROM hun_tasks
               WHERE id=%s AND assigned_role=%s""",
            (payload.task_id, agent["role"]),
        ).fetchone()
        if task is None:
            raise HTTPException(status_code=404, detail="Task not found for this agent")
        if task["status"] != "running":
            raise HTTPException(status_code=409, detail="Task must be running before sandbox execution")
        workspace = conn.execute(
            """SELECT id FROM hun_workspaces
               WHERE task_id=%s AND agent_role=%s AND status='active'
               ORDER BY updated_at DESC LIMIT 1""",
            (payload.task_id, agent["role"]),
        ).fetchone()
        if workspace is None:
            raise HTTPException(status_code=409, detail="No active workspace is linked to this task and role")

    request_id = str(uuid4())
    result = _call_runner({
        "request_id": request_id,
        "language": payload.language,
        "code": payload.code,
    })
    if result.get("request_id") != request_id:
        raise HTTPException(status_code=502, detail="Sandbox response ID mismatch")

    artifact_content = json.dumps({
        "exit_code": result.get("exit_code"),
        "stdout": result.get("stdout", ""),
        "stderr": result.get("stderr", ""),
        "timed_out": bool(result.get("timed_out")),
        "duration_ms": result.get("duration_ms"),
    }, ensure_ascii=False)
    with _connect() as conn:
        current = conn.execute(
            """SELECT id FROM hun_tasks
               WHERE id=%s AND assigned_role=%s AND status='running' FOR UPDATE""",
            (payload.task_id, agent["role"]),
        ).fetchone()
        if current is None:
            raise HTTPException(status_code=409, detail="Task state changed during sandbox execution")
        active_workspace = conn.execute(
            """SELECT id FROM hun_workspaces
               WHERE id=%s AND task_id=%s AND agent_role=%s AND status='active'""",
            (workspace["id"], payload.task_id, agent["role"]),
        ).fetchone()
        if active_workspace is None:
            raise HTTPException(status_code=409, detail="Workspace state changed during sandbox execution")
        artifact = conn.execute(
            """INSERT INTO hun_workspace_artifacts(workspace_id, kind, title, content, created_by)
               VALUES (%s,'result',%s,%s,%s)
               RETURNING id, workspace_id, kind, title, created_at""",
            (workspace["id"], "Sandbox run " + request_id[:8], artifact_content, agent["principal_key"]),
        ).fetchone()
        conn.execute("UPDATE hun_workspaces SET updated_at=now() WHERE id=%s", (workspace["id"],))
        conn.execute(
            """INSERT INTO hun_agent_runtime_audit(principal_key, action, resource, decision, reason)
               VALUES (%s,'sandbox.execute',%s,'allow','Executed Python in isolated no-network sandbox.')""",
            (agent["principal_key"], str(payload.task_id)),
        )
    return {"request_id": request_id, "task_id": payload.task_id, "result": result, "artifact": artifact}
