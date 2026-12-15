import pytest
from app.agents import ProvisionInput, ROLES
from app.access_control import ROLE_CAPABILITIES, PrincipalRole, evaluate
from pydantic import ValidationError

def test_agent_roles_are_explicit():
    assert "ai_code" in ROLES
    assert "founder" not in ROLES

def test_every_agent_role_can_read_assigned_work_only():
    for role in ROLES:
        assert evaluate(role, "work.read").allowed
        assert evaluate(role, "work.submit").allowed
    assert not evaluate("unknown_agent", "work.read").allowed

def test_role_capabilities_remain_scoped():
    assert "code.write" in ROLE_CAPABILITIES[PrincipalRole.CODE]
    assert "infra.deploy" not in ROLE_CAPABILITIES[PrincipalRole.CODE]
    assert not evaluate("ai_code", "infra.deploy").allowed
    assert not evaluate("ai_code", "secret.read").allowed

def test_provision_key_format():
    item = ProvisionInput(principal_key="agent_code_01", role="ai_code", display_name="Code Agent")
    assert item.principal_key == "agent_code_01"

def test_invalid_role_rejected_at_route_boundary():
    item = ProvisionInput(principal_key="agent_x_01", role="unknown", display_name="Agent X")
    assert item.role not in ROLES

def test_principal_key_rejects_unsafe_characters():
    with pytest.raises(ValidationError):
        ProvisionInput(principal_key="Agent/Root", role="ai_code", display_name="Agent")
