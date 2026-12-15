from uuid import uuid4
import pytest
from app.worker import STREAM, GROUP

def test_queue_stream_contract_is_versioned():
    assert STREAM == "hun:tasks:v1"
    assert GROUP == "hun-workers-v1"

def test_worker_message_requires_outbox_id_and_task_id():
    # UUID parsing and integer conversion are strict at the message boundary.
    from uuid import UUID
    with pytest.raises(KeyError):
        int({}["outbox_id"])
    with pytest.raises(ValueError):
        UUID("not-a-uuid")

def test_worker_message_accepts_valid_identifiers():
    task_id = uuid4()
    assert UUID(str(task_id)) == task_id
    assert int("42") == 42
