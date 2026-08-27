""" Stage 4: run a plan against a website and record what happened. """

from __future__ import annotations

import logging
from dataclasses import dataclass, field

from claude_agents.acceptance.planner import Step, StepAction
from claude_agents.acceptance.web_session import Session

log = logging.getLogger(__name__)


@dataclass
class StepResult:
    step: Step
    ok: bool
    detail: str


@dataclass
class Trace:
    """ Everything observed while running one plan - the input to verification (stage 5). """

    results: list[StepResult] = field(default_factory=list)
    final_url: str = ""
    final_text: str = ""

    @property
    def assertions_passed(self) -> bool:
        checks = [r for r in self.results if r.step.action is StepAction.ASSERT_TEXT]
        return bool(checks) and all(r.ok for r in checks)


class Executor:
    def __init__(self, session: Session) -> None:
        self._session = session

    def run(self, steps: list[Step]) -> Trace:
        log.info("execute: running %d step(s)", len(steps))
        trace = Trace()
        for i, step in enumerate(steps, 1):
            value = f" = {step.value!r}" if step.value else ""
            log.info("execute: step %d/%d %s %r%s", i, len(steps),
                     step.action.value, step.target, value)
            result = self._run_step(step)
            log.debug("execute: step %d/%d -> %s (%s)", i, len(steps),
                      "ok" if result.ok else "FAIL", result.detail)
            trace.results.append(result)
            # A broken interaction step makes the rest meaningless -> stop.
            # A failed assertion is a real finding -> keep checking the others.
            if not result.ok and step.action is not StepAction.ASSERT_TEXT:
                log.warning("execute: stopping early - %s step failed: %s",
                            step.action.value, result.detail)
                break

        trace.final_url = self._session.current_url()
        trace.final_text = self._session.page_text()
        return trace

    def _run_step(self, step: Step) -> StepResult:
        try:
            if step.action is StepAction.NAVIGATE:
                self._session.open(step.target)
                return StepResult(step, True, f"opened {self._session.current_url()}")

            if step.action is StepAction.FILL:
                self._session.fill(step.target, step.value or "")
                return StepResult(step, True, f"filled {step.target!r}")

            if step.action is StepAction.CLICK:
                self._session.click(step.target)
                return StepResult(step, True, f"submitted; now at {self._session.current_url()}")

            if step.action is StepAction.ASSERT_TEXT:
                found = step.target in self._session.page_text()
                return StepResult(step, found, "found" if found else f"missing: {step.target!r}")

        except Exception as exc:  # a real error (network, no form, no field, ...)
            return StepResult(step, False, f"{type(exc).__name__}: {exc}")

        return StepResult(step, False, f"unhandled action {step.action}")
