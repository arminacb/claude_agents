""" Stage 6 tests. Policy gating, and ConsoleReviewer driven by canned input. """

import pytest

from claude_agents.acceptance.executor import Trace
from claude_agents.acceptance.human_review import (
    AutoReviewer,
    ConsoleReviewer,
    ReviewPolicy,
    needs_review,
)
from claude_agents.acceptance.parser import TestCase
from claude_agents.acceptance.verifier import Outcome, Verdict

CASE = TestCase("login", "Login", "A user can log in.", "The user is logged in.")
TRACE = Trace(final_url="https://site.test/secure", final_text="logged in")


def verdict(needs_human: bool, outcome: Outcome = Outcome.FAIL) -> Verdict:
    return Verdict(outcome, needs_human, assertions_passed=False, judge=None, notes=["a note"])


@pytest.mark.parametrize(
    "policy, needs_human, expected",
    [
        (ReviewPolicy.ALL, False, True),
        (ReviewPolicy.ALL, True, True),
        (ReviewPolicy.NONE, False, False),
        (ReviewPolicy.NONE, True, False),
        (ReviewPolicy.WHEN_UNSURE, False, False),
        (ReviewPolicy.WHEN_UNSURE, True, True),
    ],
)
def test_needs_review_matrix(policy, needs_human, expected):
    assert needs_review(policy, verdict(needs_human)) is expected


def test_auto_reviewer_accepts_the_machine_verdict():
    d = AutoReviewer().review(CASE, TRACE, verdict(True, Outcome.PASS))
    assert d.outcome is Outcome.PASS
    assert d.by == "machine"
    assert d.overrode is False


def _console(*answers: str) -> ConsoleReviewer:
    it = iter(answers)
    return ConsoleReviewer(input_fn=lambda _prompt: next(it), output_fn=lambda _msg: None)


def test_console_accept_confirms_the_verdict():
    d = _console("a").review(CASE, TRACE, verdict(True, Outcome.FAIL))
    assert d.outcome is Outcome.FAIL
    assert d.by == "human"
    assert d.overrode is False


def test_console_override_to_pass():
    d = _console("p", "the assertion text was just wrong").review(
        CASE, TRACE, verdict(True, Outcome.FAIL)
    )
    assert d.outcome is Outcome.PASS
    assert d.overrode is True
    assert "wrong" in d.note


def test_console_retries_after_a_bad_answer():
    d = _console("huh?", "f", "").review(CASE, TRACE, verdict(True, Outcome.PASS))
    assert d.outcome is Outcome.FAIL
    assert d.overrode is True
