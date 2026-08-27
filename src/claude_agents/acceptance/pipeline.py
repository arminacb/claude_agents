""" Stage 7: run the pipeline for every test case, aggregate, then review.

    fetch -> parse -> ( per case:  plan -> execute -> verify ) -> aggregate -> human review

The machine finishes the whole run on its own; the human comes in once, at the end, over
the assembled report. Each case gets a fresh WebSession so one case's login cookie can't
leak into the next.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Callable

from claude_agents.acceptance.executor import Executor, Trace
from claude_agents.acceptance.human_review import (
    AutoReviewer,
    Decision,
    HumanReviewer,
    ReviewPolicy,
    needs_review,
)
from claude_agents.acceptance.parser import Ask, RequirementsParser, TestCase
from claude_agents.acceptance.planner import ActionPlanner, Step
from claude_agents.acceptance.requirements_source import FileRequirementsSource
from claude_agents.acceptance.verifier import OutcomeJudge, Outcome, Verdict, Verifier
from claude_agents.acceptance.web_session import Session, WebSession

log = logging.getLogger(__name__)

_AUTO = AutoReviewer()  # used for cases the policy says not to review


@dataclass
class CaseReport:
    case: TestCase
    steps: list[Step]
    trace: Trace
    verdict: Verdict
    decision: Decision | None = None  # attached by the review pass, after aggregation

    @property
    def outcome(self) -> Outcome:
        # before review, the machine verdict stands in
        return self.decision.outcome if self.decision else self.verdict.outcome


@dataclass
class RunReport:
    source_id: str
    cases: list[CaseReport]

    @property
    def totals(self) -> dict[str, int]:
        counts = {o.value: 0 for o in Outcome}
        for case in self.cases:
            counts[case.outcome.value] += 1
        counts["overrides"] = sum(1 for c in self.cases if c.decision and c.decision.overrode)
        return counts

    @property
    def passed(self) -> bool:
        return bool(self.cases) and all(c.outcome is Outcome.PASS for c in self.cases)


class Pipeline:
    def __init__(
        self,
        ask: Ask,
        base_url: str,
        *,
        parse_ask: Ask | None = None,
        plan_ask: Ask | None = None,
        judge_ask: Ask | None = None,
        reviewer: HumanReviewer | None = None,
        policy: ReviewPolicy = ReviewPolicy.WHEN_UNSURE,
        make_session: Callable[[], Session] = WebSession,
    ) -> None:
        # One ask for all three stages by default; pass parse_ask/plan_ask/judge_ask to
        # give a stage its own (e.g. a MeteredAsk that records that stage's cost).
        self._parser = RequirementsParser(parse_ask or ask)
        self._planner = ActionPlanner(plan_ask or ask, base_url)
        self._verifier = Verifier(OutcomeJudge(judge_ask or ask))
        self._reviewer = reviewer or AutoReviewer()
        self._policy = policy
        self._make_session = make_session

    def run(self, source: FileRequirementsSource) -> RunReport:
        log.info("run: starting acceptance pipeline")
        doc = source.fetch()
        cases = self._parser.parse(doc)

        cases_reports = []
        for i, case in enumerate(cases, 1):
            log.info("run: case %d/%d - %s", i, len(cases), case.id)
            cases_reports.append(self._run_case(case))

        report = RunReport(doc.source_id, cases_reports)
        log.info("aggregate: %d case(s) run; totals=%s", len(report.cases), report.totals)

        self._review(report)  # one human pass over the finished run
        log.info("run: done - %s", "PASS" if report.passed else "FAIL")
        return report

    def _run_case(self, case: TestCase) -> CaseReport:
        steps = self._planner.plan(case)
        trace = Executor(self._make_session()).run(steps)
        verdict = self._verifier.verify(case, trace)
        return CaseReport(case, steps, trace, verdict)

    def _review(self, report: RunReport) -> None:
        flagged = [c for c in report.cases if needs_review(self._policy, c.verdict)]
        log.info("review: one pass over %d case(s); %d need a human (policy=%s)",
                 len(report.cases), len(flagged), self._policy.value)
        for c in report.cases:
            ask_human = needs_review(self._policy, c.verdict)
            reviewer = self._reviewer if ask_human else _AUTO
            if ask_human:
                log.info("review: asking human about %s (machine says %s)",
                         c.case.id, c.verdict.outcome.value)
            c.decision = reviewer.review(c.case, c.trace, c.verdict)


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
        by = c.decision.by + (" (override)" if c.decision.overrode else "") if c.decision else "-"
        lines.append(f"| {c.case.id} - {c.case.title} | {c.outcome.value} | {by} |")

    for c in report.cases:
        lines += ["", f"## {c.case.id} - {c.outcome.value}", "", f"> {c.case.requirement_text}", ""]
        for r in c.trace.results:
            v = f" = {r.step.value!r}" if r.step.value else ""
            mark = "ok" if r.ok else "FAIL"
            lines.append(f"- [{mark}] {r.step.action.value} `{r.step.target}`{v}")
        if c.verdict.judge:
            j = c.verdict.judge
            lines += ["", f"judge: {j.verdict.value} ({j.confidence:.0%}) - {j.reason}"]
        if c.decision and c.decision.note:
            lines.append(f"decision note: {c.decision.note}")
    return "\n".join(lines) + "\n"
