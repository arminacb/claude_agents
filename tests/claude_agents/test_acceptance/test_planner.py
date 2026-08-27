""" Stage 3 tests. Canned ``ask``; check the plan is validated into real Steps. """

import json

import pytest

from claude_agents.acceptance.parser import TestCase
from claude_agents.acceptance.planner import ActionPlanner, Step, StepAction

_CASE = TestCase(
    id="successful-login",
    title="Successful login",
    requirement_text="A user with valid credentials logs in.",
    expected_outcome="The user reaches a logged-in page.",
)

_GOOD_PLAN = [
    {"action": "navigate", "target": "https://example.test/login", "value": None},
    {"action": "fill", "target": "Username", "value": "tomsmith"},
    {"action": "click", "target": "Login", "value": None},
    {"action": "assert_text", "target": "Welcome", "value": None},
]


def planner_that_replies(reply) -> ActionPlanner:
    text = reply if isinstance(reply, str) else json.dumps(reply)
    return ActionPlanner(ask=lambda _prompt: text, base_url="https://example.test/login")


def test_builds_steps_with_enum_actions():
    steps = planner_that_replies(_GOOD_PLAN).plan(_CASE)

    assert steps[0] == Step(StepAction.NAVIGATE, "https://example.test/login", None)
    assert steps[1].action is StepAction.FILL
    assert steps[1].value == "tomsmith"
    assert steps[-1].action is StepAction.ASSERT_TEXT


def test_unknown_action_is_rejected():
    bad = [{"action": "press_enter", "target": "keyboard"}]
    with pytest.raises(ValueError, match="unknown action"):
        planner_that_replies(bad).plan(_CASE)


def test_empty_target_is_rejected():
    bad = [{"action": "navigate", "target": ""}]
    with pytest.raises(ValueError):
        planner_that_replies(bad).plan(_CASE)


def test_non_list_reply_is_rejected():
    with pytest.raises(ValueError):
        planner_that_replies({"steps": _GOOD_PLAN}).plan(_CASE)


def test_base_url_is_put_in_the_prompt():
    seen = {}

    def ask(prompt: str) -> str:
        seen["prompt"] = prompt
        return json.dumps(_GOOD_PLAN)

    ActionPlanner(ask, base_url="https://the-internet.herokuapp.com/login").plan(_CASE)
    assert "https://the-internet.herokuapp.com/login" in seen["prompt"]
