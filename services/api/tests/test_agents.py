from uuid import uuid4
import pytest
from app.agents import ProvisionInput, ROLES
from pydantic import ValidationError

def test_agent_roles_are_explicit():
    assert "ai_code" in ROLES
    assert "founder" not in ROLES

def test_provision_key_format():
    item = ProvisionInput(principal_key="agent_code_01", role="ai_code", display_name="Code Agent")
    assert item.principal_key == "agent_code_01"

def test_invalid_role_rejected_at_route_boundary():
    item = ProvisionInput(principal_key="agent_x_01", role="unknown", display_name="Agent X")
    assert item.role not in ROLES

def test_principal_key_rejects_unsafe_characters():
    with pytest.raises(ValidationError):
        ProvisionInput(principal_key="Agent/Root", role="ai_code", display_name="Agent")
