from uuid import uuid4
import pytest
from app.worker import STREAM, GROUP, _parse_fields

def test_queue_stream_contract_is_versioned():
    assert STREAM == "hun:tasks:v1"
    assert GROUP == "hun-workers-v1"

def test_worker_message_requires_outbox_id_and_task_id():
    with pytest.raises(KeyError):
        _parse_fields({})
    with pytest.raises(ValueError):
        _parse_fields({"outbox_id": "1", "task_id": "not-a-uuid"})

def test_worker_message_accepts_valid_identifiers():
    task_id = uuid4()
    outbox_id, parsed_task_id = _parse_fields({"outbox_id": "42", "task_id": str(task_id)})
    assert outbox_id == 42
    assert parsed_task_id == task_id

def test_worker_rejects_non_positive_outbox_id():
    with pytest.raises(ValueError):
        _parse_fields({"outbox_id": "0", "task_id": str(uuid4())})
