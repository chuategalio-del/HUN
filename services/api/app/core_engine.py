"""Deterministic HUN Core task planner and lifecycle rules; no external execution."""
from dataclasses import dataclass
from enum import StrEnum
from uuid import UUID

class TaskStatus(StrEnum):
    QUEUED = "queued"
    PLANNED = "planned"
    RUNNING = "running"
    REVIEW = "review"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"

class Specialist(StrEnum):
    CORE = "ai_core"
    CODE = "ai_code"
    DESIGN = "ai_design"
    SERVER = "ai_server"
    RESEARCH = "ai_research"
    SECURITY = "ai_security"
    TEST = "ai_test"
    BUSINESS = "ai_business"
    DATA = "ai_data"

@dataclass(frozen=True)
class TaskPlan:
    specialist: Specialist
    capability: str
    rationale: str
    requires_review: bool = True

# Conservative keyword routing is a starting heuristic, not an AI model.
ROUTES = (
    (("security", "vulnerability", "permission", "secret"), Specialist.SECURITY, "security.audit"),
    (("deploy", "server", "database", "infrastructure", "railway"), Specialist.SERVER, "infra.propose"),
    (("website", "web app", "api", "code", "software", "bug"), Specialist.CODE, "code.write"),
    (("design", "logo", "interface", "ui", "ux"), Specialist.DESIGN, "design.write"),
    (("research", "investigate", "compare", "study"), Specialist.RESEARCH, "research.write"),
    (("customer", "sales", "business", "market"), Specialist.BUSINESS, "business.draft"),
    (("data", "analytics", "report", "metrics"), Specialist.DATA, "data.analyze"),
    (("test", "quality", "verify"), Specialist.TEST, "test.run"),
)

ALLOWED_TRANSITIONS = {
    TaskStatus.QUEUED: {TaskStatus.PLANNED, TaskStatus.CANCELLED},
    TaskStatus.PLANNED: {TaskStatus.RUNNING, TaskStatus.CANCELLED},
    TaskStatus.RUNNING: {TaskStatus.REVIEW, TaskStatus.FAILED, TaskStatus.CANCELLED},
    TaskStatus.REVIEW: {TaskStatus.SUCCEEDED, TaskStatus.FAILED, TaskStatus.RUNNING},
    TaskStatus.FAILED: {TaskStatus.QUEUED, TaskStatus.CANCELLED},
    TaskStatus.SUCCEEDED: set(),
    TaskStatus.CANCELLED: set(),
}

def plan_task(goal: str) -> TaskPlan:
    normalized = " ".join(goal.lower().split())
    if not normalized:
        raise ValueError("A non-empty goal is required.")
    for keywords, specialist, capability in ROUTES:
        if any(word in normalized for word in keywords):
            return TaskPlan(specialist, capability, f"Matched domain keywords for {specialist.value}.")
    return TaskPlan(Specialist.CORE, "work.coordinate", "No specialist domain matched; Core retains coordination.")

def transition(current: str, target: str) -> TaskStatus:
    try:
        source, destination = TaskStatus(current), TaskStatus(target)
    except ValueError as exc:
        raise ValueError("Unknown task status.") from exc
    if destination not in ALLOWED_TRANSITIONS[source]:
        raise ValueError(f"Invalid task transition: {source.value} -> {destination.value}")
    return destination
