""" Stage 5 tests. The judge is a canned ``ask``; we check the combination logic. """

import json

import pytest

from claude_agents.acceptance.executor import StepResult, Trace
from claude_agents.acceptance.parser import TestCase
from claude_agents.acceptance.planner import Step, StepAction
from claude_agents.acceptance.verifier import Outcome, OutcomeJudge, Verifier

CASE = TestCase("login", "Login", "A user can log in.", "The user is logged in.")


def verifier(judge_says: str, confidence: float, min_confidence: float = 0.6) -> Verifier:
    reply = json.dumps({"verdict": judge_says, "confidence": confidence, "reason": "canned"})
    return Verifier(OutcomeJudge(ask=lambda _prompt: reply), min_confidence=min_confidence)


def trace_with_assertion(passed: bool) -> Trace:
    step = Step(StepAction.ASSERT_TEXT, "some text")
    return Trace(results=[StepResult(step, passed, "d")], final_url="u", final_text="page")


def test_assertions_and_judge_agree_confidently_no_human():
    v = verifier("pass", 0.95).verify(CASE, trace_with_assertion(True))
    assert v.outcome is Outcome.PASS
    assert v.needs_human is False


def test_assertions_and_judge_both_fail_no_human():
    v = verifier("fail", 0.9).verify(CASE, trace_with_assertion(False))
    assert v.outcome is Outcome.FAIL
    assert v.needs_human is False


def test_disagreement_flags_for_human_and_keeps_the_concrete_verdict():
    # assertion failed, but the judge says pass
    v = verifier("pass", 0.9).verify(CASE, trace_with_assertion(False))
    assert v.outcome is Outcome.FAIL          # the concrete signal wins
    assert v.needs_human is True
    assert any("DISAGREEMENT" in n for n in v.notes)


def test_low_judge_confidence_flags_for_human_even_when_they_agree():
    v = verifier("pass", 0.3).verify(CASE, trace_with_assertion(True))
    assert v.outcome is Outcome.PASS
    assert v.needs_human is True


@pytest.mark.parametrize("reply", [
    '{"confidence": 0.9, "reason": "x"}',            # no verdict
    '{"verdict": "maybe", "confidence": 0.9}',       # unknown verdict
    '{"verdict": "error", "confidence": 0.9}',       # not a verdict the judge may give
    '{"verdict": "pass", "confidence": "high"}',     # non-numeric confidence
    '{"verdict": "pass"}',                           # no confidence
    '["pass", 0.9]',                                 # not an object
])
def test_malformed_judge_reply_raises_a_clear_valueerror(reply):
    judge = OutcomeJudge(ask=lambda _p: reply)
    with pytest.raises(ValueError):
        judge.judge(CASE, trace_with_assertion(True))


def test_broken_interaction_step_is_error_and_judge_is_not_called():
    called = []
    judge = OutcomeJudge(ask=lambda _p: called.append(1) or "{}")
    broken = Trace(results=[StepResult(Step(StepAction.FILL, "u", "x"), False, "boom")])

    v = Verifier(judge).verify(CASE, broken)

    assert v.outcome is Outcome.ERROR
    assert v.needs_human is True
    assert v.judge is None
    assert called == []  # no point asking the judge about a run that didn't finish
