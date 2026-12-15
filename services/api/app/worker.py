"""HUN queue transport worker.

This process reliably transports task-created events and records receipts.
It deliberately does not execute task instructions or run arbitrary code.
"""
import logging
import os
import socket
import time
from uuid import UUID

import psycopg
import redis
from psycopg.rows import dict_row

LOG = logging.getLogger("hun.worker")
STREAM = "hun:tasks:v1"
GROUP = "hun-workers-v1"
WORKER_ID = os.environ.get("HUN_WORKER_ID", socket.gethostname())

def _dsn() -> str:
    value = os.environ.get("DATABASE_URL", "").replace("postgresql+psycopg://", "postgresql://", 1)
    if not value:
        raise RuntimeError("DATABASE_URL is required")
    return value

def _redis():
    url = os.environ.get("REDIS_URL")
    if not url:
        raise RuntimeError("REDIS_URL is required")
    return redis.Redis.from_url(url, decode_responses=True, socket_connect_timeout=5, socket_timeout=10)

def _ensure_group(client):
    try:
        client.xgroup_create(STREAM, GROUP, id="0", mkstream=True)
    except redis.exceptions.ResponseError as exc:
        if "BUSYGROUP" not in str(exc):
            raise

def dispatch_outbox(client, limit: int = 25) -> int:
    """Publish committed outbox rows; duplicate delivery is handled by receipt uniqueness."""
    published = 0
    failure = None
    with psycopg.connect(_dsn(), row_factory=dict_row, connect_timeout=5) as conn:
        rows = conn.execute(
            """SELECT id, task_id FROM hun_task_outbox
               WHERE published_at IS NULL ORDER BY id
               FOR UPDATE SKIP LOCKED LIMIT %s""",
            (limit,),
        ).fetchall()
        for row in rows:
            try:
                client.xadd(STREAM, {"outbox_id": str(row["id"]), "task_id": str(row["task_id"])})
            except Exception as exc:
                conn.execute(
                    "UPDATE hun_task_outbox SET attempts=attempts+1, last_error=%s WHERE id=%s",
                    (type(exc).__name__, row["id"]),
                )
                failure = exc
                break
            conn.execute(
                """UPDATE hun_task_outbox
                   SET published_at=now(), attempts=attempts+1, last_error=NULL WHERE id=%s""",
                (row["id"],),
            )
            published += 1
    if failure is not None:
        raise failure
    return published

def _parse_fields(fields: dict) -> tuple[int, UUID]:
    outbox_id = int(fields["outbox_id"])
    task_id = UUID(fields["task_id"])
    if outbox_id < 1:
        raise ValueError("Invalid outbox event id")
    return outbox_id, task_id

def _record_receipt(client, message_id: str, fields: dict) -> None:
    outbox_id, task_id = _parse_fields(fields)
    with psycopg.connect(_dsn(), row_factory=dict_row, connect_timeout=5) as conn:
        exists = conn.execute(
            "SELECT 1 FROM hun_task_outbox WHERE id=%s AND task_id=%s",
            (outbox_id, task_id),
        ).fetchone()
        if exists is None:
            raise ValueError("Queue message references an unknown outbox event")
        conn.execute(
            """INSERT INTO hun_worker_receipts(message_id, outbox_id, task_id, worker_id, status, detail)
               VALUES (%s,%s,%s,%s,'accepted','Queue event received; execution awaits an agent runtime.')
               ON CONFLICT (outbox_id) DO NOTHING""",
            (message_id, outbox_id, task_id, WORKER_ID),
        )

def _handle_messages(client, messages):
    for message_id, fields in messages:
        try:
            _record_receipt(client, message_id, fields)
            client.xack(STREAM, GROUP, message_id)
        except Exception:
            LOG.exception('Could not process queue message %s', message_id)

def run():
    logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"))
    client = _redis()
    _ensure_group(client)
    LOG.info("HUN queue worker started: %s", WORKER_ID)
    while True:
        try:
            dispatch_outbox(client)
            claimed = client.xautoclaim(STREAM, GROUP, WORKER_ID, min_idle_time=60000, start_id="0-0", count=10)
            _handle_messages(client, claimed[1])
            batches = client.xreadgroup(GROUP, WORKER_ID, {STREAM: ">"}, count=10, block=5000)
            for _, messages in batches:
                _handle_messages(client, messages)
        except KeyboardInterrupt:
            LOG.info("HUN queue worker stopping")
            return
        except Exception:
            LOG.exception("Queue worker iteration failed")
            time.sleep(3)

if __name__ == "__main__":
    run()
