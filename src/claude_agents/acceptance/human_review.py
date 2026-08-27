""" Stage 6: a human reviews the verdict - but only when it's worth their time.

A human gate on *every* result would defeat the point of automating. So a ``ReviewPolicy``
decides when a person is consulted; by default, only when Stage 5 set ``needs_human``
(assertions and judge disagreed, or the judge wasn't confident).

Two reviewers with the same shape (a ``HumanReviewer``):
  - ``ConsoleReviewer`` asks a person at the terminal
  - ``AutoReviewer`` just accepts the machine verdict - for unattended runs and tests
"""

from __future__ import annotations

import enum
import logging
from dataclasses import dataclass
from typing import Callable, Protocol

from claude_agents.acceptance.executor import Trace
from claude_agents.acceptance.parser import TestCase
from claude_agents.acceptance.verifier import Outcome, Verdict

log = logging.getLogger(__name__)


class ReviewPolicy(str, enum.Enum):
    ALL = "all"                  # a person sees every result
    WHEN_UNSURE = "when_unsure"  # a person sees only results the verifier flagged
    NONE = "none"                # no person; the verifier's verdict stands


@dataclass
class Decision:
    outcome: Outcome
    by: str         # "machine" or "human"
    overrode: bool  # did a human change the machine's verdict?
    note: str = ""


def needs_review(policy: ReviewPolicy, verdict: Verdict) -> bool:
    if policy is ReviewPolicy.ALL:
        return True
    if policy is ReviewPolicy.NONE:
        return False
    return verdict.needs_human


class HumanReviewer(Protocol):
    """ Anything with this method can be the reviewer - no base class to inherit. """

    def review(self, case: TestCase, trace: Trace, verdict: Verdict) -> Decision: ...


class AutoReviewer:
    def review(self, case: TestCase, trace: Trace, verdict: Verdict) -> Decision:
        return Decision(verdict.outcome, by="machine", overrode=False,
                        note="accepted without review")


class ConsoleReviewer:
    def __init__(
        self,
        input_fn: Callable[[str], str] = input,
        output_fn: Callable[[str], None] = print,
    ) -> None:
        self._input = input_fn
        self._print = output_fn

    def review(self, case: TestCase, trace: Trace, verdict: Verdict) -> Decision:
        self._show(case, trace, verdict)
        for _ in range(5):
            choice = self._input("  [a]ccept  [p]ass  [f]ail  > ").strip().lower()[:1]
            if choice in ("", "a"):
                return Decision(verdict.outcome, by="human", overrode=False,
                                note="confirmed machine verdict")
            if choice == "p":
                return self._override(verdict, Outcome.PASS)
            if choice == "f":
                return self._override(verdict, Outcome.FAIL)
            self._print(f"  ? didn't understand {choice!r}")

        self._print("  too many bad answers - accepting machine verdict")
        return Decision(verdict.outcome, by="human", overrode=False, note="defaulted")

    def _override(self, verdict: Verdict, outcome: Outcome) -> Decision:
        note = self._input("  why? (optional) > ").strip()
        if outcome is not verdict.outcome:
            log.info("review: human overrode %s -> %s", verdict.outcome.value, outcome.value)
        return Decision(
            outcome,
            by="human",
            overrode=outcome is not verdict.outcome,
            note=note or f"overrode {verdict.outcome.value} -> {outcome.value}",
        )

    def _show(self, case: TestCase, trace: Trace, verdict: Verdict) -> None:
        self._print("\n" + "-" * 64)
        self._print(f"REVIEW  {case.id} - {case.title}")
        self._print(f"requirement:  {case.requirement_text}")
        self._print(f"machine says: {verdict.outcome.value}  (needs_human={verdict.needs_human})")
        for note in verdict.notes:
            self._print(f"    - {note}")
        self._print(f"final url:    {trace.final_url}")
        self._print("-" * 64)
