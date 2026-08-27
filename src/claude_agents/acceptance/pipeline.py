""" Stage 7: run all six stages for every test case, then report.

    fetch  ->  parse  ->  (per case:  plan -> execute -> verify -> review)  ->  report

Each case gets a fresh WebSession, so one case's login cookie can't leak into the next.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from anthropic import Anthropic

from claude_agents.acceptance.executor import Executor, Trace
from claude_agents.acceptance.parser import RequirementsParser, TestCase
from claude_agents.acceptance.planner import ActionPlanner, Step
from claude_agents.acceptance.requirements_source import FileRequirementsSource
from claude_agents.acceptance.human_review import (
    AutoReviewer,
    Decision,
    HumanReviewer,
    ReviewPolicy,
    needs_review,
)
from claude_agents.acceptance.verifier import OutcomeJudge, Outcome, Verdict, Verifier
from claude_agents.acceptance.web_session import WebSession
from claude_agents.config import Config

_AUTO = AutoReviewer()  # used for cases the policy says not to review


@dataclass
class CaseReport:
    case: TestCase
    steps: list[Step]
    trace: Trace
    verdict: Verdict
    decision: Decision

    @property
    def outcome(self) -> Outcome:
        return self.decision.outcome


@dataclass
class RunReport:
    source_id: str
    cases: list[CaseReport]

    @property
    def totals(self) -> dict[str, int]:
        counts = {o.value: 0 for o in Outcome}
        for case in self.cases:
            counts[case.outcome.value] += 1
        counts["overrides"] = sum(1 for c in self.cases if c.decision.overrode)
        return counts

    @property
    def passed(self) -> bool:
        return bool(self.cases) and all(c.outcome is Outcome.PASS for c in self.cases)


class Pipeline:
    def __init__(
        self,
        client: Anthropic,
        config: Config,
        base_url: str,
        *,
        reviewer: HumanReviewer | None = None,
        policy: ReviewPolicy = ReviewPolicy.WHEN_UNSURE,
        make_session: Callable[[], WebSession] = WebSession,
    ) -> None:
        self._parser = RequirementsParser(client, config)
        self._planner = ActionPlanner(client, config, base_url)
        self._verifier = Verifier(OutcomeJudge(client, config))
        self._reviewer = reviewer or AutoReviewer()
        self._policy = policy
        self._make_session = make_session

    def run(self, source: FileRequirementsSource) -> RunReport:
        doc = source.fetch()
        cases = self._parser.parse(doc)
        return RunReport(doc.source_id, [self._run_case(c) for c in cases])

    def _run_case(self, case: TestCase) -> CaseReport:
        steps = self._planner.plan(case)
        trace = Executor(self._make_session()).run(steps)
        verdict = self._verifier.verify(case, trace)

        reviewer = self._reviewer if needs_review(self._policy, verdict) else _AUTO
        decision = reviewer.review(case, trace, verdict)

        return CaseReport(case, steps, trace, verdict, decision)


# --- rendering ----------------------------------------------------------

def print_summary(report: RunReport, out: Callable[[str], None] = print) -> None:
    t = report.totals
    out("\n" + "=" * 64)
    out(f"ACCEPTANCE RUN - {report.source_id}")
    out("=" * 64)
    for c in report.cases:
        out(f"  {c.outcome.value.upper():7} {c.case.id} - {c.case.title}")
    out("-" * 64)
    out(f"  {t['pass']}/{len(report.cases)} passed"
        f"   ({t['fail']} failed, {t['error']} error, {t['overrides']} human overrides)")
    out(f"  RESULT: {'PASS' if report.passed else 'FAIL'}")
    out("=" * 64)


def to_markdown(report: RunReport) -> str:
    t = report.totals
    lines = [
        f"# Acceptance run - {report.source_id}",
        "",
        f"**{'PASS' if report.passed else 'FAIL'}** - "
        f"{t['pass']}/{len(report.cases)} passed, {t['fail']} failed, {t['error']} error, "
        f"{t['overrides']} human overrides",
        "",
        "| case | outcome | decided by |",
        "| --- | --- | --- |",
    ]
    for c in report.cases:
        by = c.decision.by + (" (override)" if c.decision.overrode else "")
        lines.append(f"| {c.case.id} - {c.case.title} | {c.outcome.value} | {by} |")

    for c in report.cases:
        lines += ["", f"## {c.case.id} - {c.outcome.value}", "", f"> {c.case.requirement_text}", ""]
        for r in c.trace.results:
            v = f" = {r.step.value!r}" if r.step.value else ""
            lines.append(f"- [{'ok' if r.ok else 'FAIL'}] {r.step.action.value} `{r.step.target}`{v}")
        if c.verdict.judge:
            j = c.verdict.judge
            lines += ["", f"judge: {j.verdict.value} ({j.confidence:.0%}) - {j.reason}"]
        if c.decision.note:
            lines.append(f"decision note: {c.decision.note}")
    return "\n".join(lines) + "\n"
