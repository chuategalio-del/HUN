from app.access_control import evaluate

def test_unknown_role_is_denied():
    decision = evaluate("unknown", "code.read")
    assert not decision.allowed

def test_role_cannot_use_other_domain():
    decision = evaluate("ai_code", "billing.change")
    assert not decision.allowed
    assert not decision.requires_founder_approval

def test_high_impact_action_requires_founder_approval():
    decision = evaluate("ai_server", "infra.deploy")
    assert not decision.allowed
    assert decision.requires_founder_approval

def test_guarded_action_requires_approval():
    decision = evaluate("ai_code", "code.write")
    assert not decision.allowed
    assert decision.requires_founder_approval

def test_unknown_action_is_denied():
    decision = evaluate("ai_core", "arbitrary.execute")
    assert not decision.allowed

def test_founder_has_authority_after_identity_verification_by_caller():
    decision = evaluate("founder", "billing.change")
    assert decision.allowed
    assert not decision.requires_founder_approval


def test_only_code_and_test_roles_can_execute_isolated_sandbox():
    assert evaluate("ai_code", "sandbox.execute").allowed
    assert evaluate("ai_test", "sandbox.execute").allowed
    assert not evaluate("ai_research", "sandbox.execute").allowed
    assert not evaluate("unknown", "sandbox.execute").allowed
