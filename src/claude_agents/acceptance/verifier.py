""" Stage 5: verify the outcome - literal assertions plus an LLM judge, combined.

The executor already told us whether the literal ``assert_text`` checks passed. That's a
weak signal on its own: a passing assert can still miss a broken feature, and a failing
assert can just mean the page reworded something.

So we get a second opinion from the model - given the requirement, what the run did, and
the final page, did the app actually meet the requirement? Then we combine the two.

The important output is ``needs_human``: when the assertions and the judge DISAGREE, or
the judge isn't confident, the machine shouldn't decide alone - Stage 6 asks a person.
"""

from __future__ import annotations

import enum
from dataclasses import dataclass, field

from anthropic import Anthropic

from claude_agents.acceptance.executor import Trace
from claude_agents.acceptance.parser import TestCase
from claude_agents.acceptance.planner import StepAction
from claude_agents.agents.base import Agent
from claude_agents.config import Config
from claude_agents.utils import extract_json


class Outcome(str, enum.Enum):
    PASS = "pass"
    FAIL = "fail"
    UNCLEAR = "unclear"
    ERROR = "error"  # the run itself broke - there's nothing to judge


@dataclass
class JudgeVerdict:
    verdict: Outcome  # only PASS / FAIL / UNCLEAR
    confidence: float
    reason: str


@dataclass
class Verdict:
    outcome: Outcome
    needs_human: bool
    assertions_passed: bool
    judge: JudgeVerdict | None
    notes: list[str] = field(default_factory=list)


_PROMPT = """\
You are a QA reviewer. Decide whether the application met the requirement below.

requirement:      {requirement_text}
expected outcome: {expected_outcome}

What the automated run did:
{step_log}

Final URL: {final_url}
Final page text:
\"\"\"
{final_text}
\"\"\"

Reply with ONLY this JSON object:
  {{"verdict": "pass" | "fail" | "unclear",
    "confidence": <number 0.0 to 1.0>,
    "reason": "one sentence"}}
"""


def _render_steps(trace: Trace) -> str:
    lines = []
    for r in trace.results:
        value = f" = {r.step.value!r}" if r.step.value else ""
        lines.append(f"  [{'ok' if r.ok else 'FAIL'}] {r.step.action.value} {r.step.target!r}{value} -> {r.detail}")
    return "\n".join(lines)


class OutcomeJudge:
    def __init__(self, client: Anthropic, config: Config) -> None:
        self._client = client
        self._config = config

    def judge(self, case: TestCase, trace: Trace) -> JudgeVerdict:
        agent = Agent(self._client, self._config)
        reply = agent.think(
            _PROMPT.format(
                requirement_text=case.requirement_text,
                expected_outcome=case.expected_outcome,
                step_log=_render_steps(trace),
                final_url=trace.final_url or "(unknown)",
                final_text=(trace.final_text or "(no page text)")[:2000],
            )
        )
        raw = extract_json(reply)
        return JudgeVerdict(
            verdict=Outcome(str(raw["verdict"]).lower()),
            confidence=max(0.0, min(1.0, float(raw["confidence"]))),
            reason=str(raw.get("reason", "")).strip(),
        )


class Verifier:
    def __init__(self, judge: OutcomeJudge, min_confidence: float = 0.6) -> None:
        self._judge = judge
        self._min_confidence = min_confidence

    def verify(self, case: TestCase, trace: Trace) -> Verdict:
        # 1. Did an interaction step break? Then there's nothing to judge.
        broke = [
            r for r in trace.results
            if not r.ok and r.step.action is not StepAction.ASSERT_TEXT
        ]
        if broke:
            return Verdict(
                outcome=Outcome.ERROR,
                needs_human=True,
                assertions_passed=False,
                judge=None,
                notes=[f"run broke at: {broke[0].step.action.value} - {broke[0].detail}"],
            )

        asserts_ok = trace.assertions_passed
        machine = Outcome.PASS if asserts_ok else Outcome.FAIL
        judge = self._judge.judge(case, trace)

        notes = [
            f"assertions {'passed' if asserts_ok else 'failed'}",
            f"judge: {judge.verdict.value} ({judge.confidence:.0%}) - {judge.reason}",
        ]

        # 2. Assertions and judge agree, and the judge is confident -> settled.
        if judge.verdict is machine and judge.confidence >= self._min_confidence:
            return Verdict(machine, needs_human=False, assertions_passed=asserts_ok,
                           judge=judge, notes=notes)

        # 3. Disagreement or low confidence -> a person should look.
        if judge.verdict is not machine:
            notes.append(f"DISAGREEMENT: assertions={machine.value}, judge={judge.verdict.value}")
        if judge.confidence < self._min_confidence:
            notes.append(f"judge confidence below {self._min_confidence:.0%}")
        return Verdict(machine, needs_human=True, assertions_passed=asserts_ok,
                       judge=judge, notes=notes)
