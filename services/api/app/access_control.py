"""HUN authorization policy primitives. Deny by default; no implicit AI privileges."""
from dataclasses import dataclass
from enum import StrEnum

class PrincipalRole(StrEnum):
    FOUNDER = "founder"
    CORE = "ai_core"
    CODE = "ai_code"
    DESIGN = "ai_design"
    SERVER = "ai_server"
    RESEARCH = "ai_research"
    SECURITY = "ai_security"
    TEST = "ai_test"
    BUSINESS = "ai_business"
    DATA = "ai_data"

class Risk(StrEnum):
    LOW = "low"
    GUARDED = "guarded"
    HIGH = "high"
    CRITICAL = "critical"

@dataclass(frozen=True)
class Decision:
    allowed: bool
    requires_founder_approval: bool
    reason: str

ROLE_CAPABILITIES: dict[PrincipalRole, frozenset[str]] = {
    PrincipalRole.FOUNDER: frozenset({"*"}),
    PrincipalRole.CORE: frozenset({"work.read", "work.submit", "work.coordinate", "task.dispatch"}),
    PrincipalRole.CODE: frozenset({"work.submit", "work.read", "code.read", "code.write", "test.run", "sandbox.execute"}),
    PrincipalRole.DESIGN: frozenset({"work.submit", "work.read", "design.read", "design.write"}),
    PrincipalRole.SERVER: frozenset({"work.submit", "work.read", "infra.read", "infra.propose", "infra.deploy"}),
    PrincipalRole.RESEARCH: frozenset({"work.submit", "work.read", "research.read", "research.write"}),
    PrincipalRole.SECURITY: frozenset({"work.submit", "work.read", "security.read", "security.audit", "security.propose"}),
    PrincipalRole.TEST: frozenset({"work.submit", "work.read", "test.run", "test.read", "sandbox.execute"}),
    PrincipalRole.BUSINESS: frozenset({"work.submit", "work.read", "business.read", "business.draft"}),
    PrincipalRole.DATA: frozenset({"work.submit", "work.read", "data.read", "data.analyze"}),
}

RISK_BY_ACTION: dict[str, Risk] = {
    "code.write": Risk.GUARDED, "design.write": Risk.GUARDED,
    "research.write": Risk.GUARDED, "business.draft": Risk.GUARDED,
    "infra.propose": Risk.GUARDED, "task.dispatch": Risk.GUARDED,
    "infra.deploy": Risk.HIGH, "customer.publish": Risk.HIGH,
    "secret.read": Risk.CRITICAL, "secret.rotate": Risk.CRITICAL,
    "data.export": Risk.HIGH, "data.delete": Risk.CRITICAL,
    "user.delete": Risk.CRITICAL, "billing.change": Risk.CRITICAL,
    "access.grant": Risk.CRITICAL, "access.revoke": Risk.CRITICAL,
    "security.policy.change": Risk.CRITICAL,
}

def evaluate(role: str, action: str, *, founder_approval: bool = False) -> Decision:
    """Evaluate a capability request without performing the requested action."""
    try:
        principal = PrincipalRole(role)
    except ValueError:
        return Decision(False, False, "Unknown principal role; deny by default.")
    known = {cap for caps in ROLE_CAPABILITIES.values() for cap in caps if cap != "*"}
    if not action or (action not in RISK_BY_ACTION and action not in known):
        return Decision(False, False, "Unknown action; deny by default.")
    risk = RISK_BY_ACTION.get(action, Risk.LOW)
    if principal == PrincipalRole.FOUNDER:
        return Decision(True, False, "Founder authority verified by caller.")
    permitted = action in ROLE_CAPABILITIES[principal]
    if not permitted:
        return Decision(False, False, "Role does not possess this capability.")
    if risk in (Risk.HIGH, Risk.CRITICAL):
        return Decision(False, True, "High-impact action requires explicit Founder approval.")
    if risk == Risk.GUARDED and not founder_approval:
        return Decision(False, True, "Guarded action requires Founder approval in this milestone.")
    return Decision(True, False, "Capability allowed by current policy.")
