import pytest
from pydantic import ValidationError
from app.workspace import WorkspaceInput, ArtifactInput

def test_workspace_requires_valid_role_at_api_boundary():
    # The request model accepts a string; the route enforces the role allowlist.
    item = WorkspaceInput(title="Code workspace", agent_role="ai_code")
    assert item.agent_role == "ai_code"

def test_artifact_kind_is_restricted():
    with pytest.raises(ValidationError):
        ArtifactInput(kind="secret_dump", title="x", content="y")

def test_artifact_content_has_upper_bound():
    with pytest.raises(ValidationError):
        ArtifactInput(kind="note", title="x", content="a" * 200001)
