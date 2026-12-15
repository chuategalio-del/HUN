import pytest
from app.core_engine import Specialist, plan_task, transition

@pytest.mark.parametrize(("goal","expected"), [
    ("Build a website and API", Specialist.CODE),
    ("Audit security and permissions", Specialist.SECURITY),
    ("Deploy the server infrastructure", Specialist.SERVER),
    ("Research market alternatives", Specialist.RESEARCH),
    ("Create a user interface design", Specialist.DESIGN),
    ("Analyze business metrics data", Specialist.BUSINESS),
    ("Run test quality checks", Specialist.TEST),
])
def test_domain_routing(goal, expected):
    assert plan_task(goal).specialist == expected

def test_empty_goal_rejected():
    with pytest.raises(ValueError):
        plan_task("  ")

def test_valid_task_transition():
    assert transition("planned", "running").value == "running"

def test_invalid_terminal_transition_rejected():
    with pytest.raises(ValueError):
        transition("succeeded", "running")
