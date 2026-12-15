import pytest
from pydantic import ValidationError
from app.sandbox import SandboxExecuteInput
from app.sandbox_runner import validate_job, _truncate, MAX_OUTPUT_CHARS


def test_sandbox_only_accepts_python():
    with pytest.raises(ValidationError):
        SandboxExecuteInput(task_id="00000000-0000-0000-0000-000000000001", language="bash", code="echo unsafe")


def test_sandbox_code_is_bounded():
    with pytest.raises(ValidationError):
        SandboxExecuteInput(task_id="00000000-0000-0000-0000-000000000001", code="x" * 50_001)


def test_runner_validates_payload_contract():
    request_id, code = validate_job({"request_id": "run-1", "language": "python", "code": "print(1)"})
    assert request_id == "run-1"
    assert code == "print(1)"


def test_runner_rejects_other_languages_and_bad_code():
    with pytest.raises(ValueError):
        validate_job({"request_id": "run-1", "language": "bash", "code": "echo 1"})
    with pytest.raises(ValueError):
        validate_job({"request_id": "run-1", "language": "python", "code": ""})


def test_runner_truncates_large_output():
    result = _truncate("x" * (MAX_OUTPUT_CHARS + 10))
    assert len(result) < MAX_OUTPUT_CHARS + 40
    assert result.endswith("[output truncated]")
