""" Stage 7 tests. Whole pipeline, offline: canned ask + FakeSession + a temp requirements file. """

import json
import logging

from claude_agents.acceptance.human_review import AutoReviewer, ConsoleReviewer, ReviewPolicy
from claude_agents.acceptance.pipeline import Pipeline, print_summary, to_markdown
from claude_agents.acceptance.requirements_source import FileRequirementsSource
from claude_agents.acceptance.verifier import Outcome

from tests.claude_agents.test_acceptance.fakes import FakeSession

_TWO_CASES = [
    {"id": "ac-1", "title": "One", "requirement_text": "req one", "expected_outcome": "out one"},
    {"id": "ac-2", "title": "Two", "requirement_text": "req two", "expected_outcome": "out two"},
]
_PLAN = [
    {"action": "navigate", "target": "https://site.test/login"},
    {"action": "assert_text", "target": "SECURE"},
]


def make_ask(judge_verdict: str = "pass"):
    def ask(prompt: str) -> str:
        if "REQUIREMENTS DOCUMENT" in prompt:
            return json.dumps(_TWO_CASES)
        if "TEST CASE" in prompt:
            return json.dumps(_PLAN)
        if "QA reviewer" in prompt:
            return json.dumps({"verdict": judge_verdict, "confidence": 0.9, "reason": "canned"})
        raise AssertionError(f"unexpected prompt: {prompt[:60]!r}")

    return ask


def write_reqs(tmp_path) -> FileRequirementsSource:
    path = tmp_path / "reqs.md"
    path.write_text("AC-1 ...\nAC-2 ...", encoding="utf-8")
    return FileRequirementsSource(path)


def test_all_pass_nothing_flagged(tmp_path):
    pipeline = Pipeline(
        make_ask("pass"),
        "https://site.test/login",
        reviewer=AutoReviewer(),
        make_session=lambda: FakeSession({"*": "SECURE AREA"}),
    )
    report = pipeline.run(write_reqs(tmp_path))

    assert len(report.cases) == 2
    assert report.passed is True
    assert report.totals["pass"] == 2
    assert all(c.decision.by == "machine" for c in report.cases)
    assert all(c.verdict.needs_human is False for c in report.cases)


def test_judge_disagrees_case_is_flagged_but_unattended_keeps_machine_verdict(tmp_path):
    pipeline = Pipeline(
        make_ask("fail"),  # assertions will pass, judge says fail -> disagreement
        "https://site.test/login",
        reviewer=AutoReviewer(),
        policy=ReviewPolicy.WHEN_UNSURE,
        make_session=lambda: FakeSession({"*": "SECURE AREA"}),
    )
    report = pipeline.run(write_reqs(tmp_path))

    assert all(c.verdict.needs_human is True for c in report.cases)
    assert all(c.outcome is Outcome.PASS for c in report.cases)  # concrete assertion result kept
    assert all(c.decision.by == "machine" for c in report.cases)


def test_flagged_case_goes_to_the_console_reviewer_who_overrides(tmp_path):
    answers = iter(["f", "judge was right, this is actually broken"] * 2)
    reviewer = ConsoleReviewer(input_fn=lambda _p: next(answers), output_fn=lambda _m: None)

    pipeline = Pipeline(
        make_ask("fail"),
        "https://site.test/login",
        reviewer=reviewer,
        policy=ReviewPolicy.WHEN_UNSURE,
        make_session=lambda: FakeSession({"*": "SECURE AREA"}),
    )
    report = pipeline.run(write_reqs(tmp_path))

    assert all(c.decision.by == "human" and c.decision.overrode for c in report.cases)
    assert all(c.outcome is Outcome.FAIL for c in report.cases)
    assert report.totals["overrides"] == 2


def test_the_whole_run_finishes_before_any_review_happens(tmp_path):
    log: list[str] = []

    def ask(prompt: str) -> str:
        if "REQUIREMENTS DOCUMENT" in prompt:
            return json.dumps(_TWO_CASES)
        if "TEST CASE" in prompt:
            return json.dumps(_PLAN)
        if "QA reviewer" in prompt:
            log.append("verify")
            return json.dumps({"verdict": "fail", "confidence": 0.9, "reason": "x"})
        raise AssertionError(prompt)

    def record(_prompt: str) -> str:
        log.append("review")
        return "a"

    pipeline = Pipeline(
        ask,
        "https://site.test/login",
        reviewer=ConsoleReviewer(input_fn=record, output_fn=lambda _m: None),
        policy=ReviewPolicy.WHEN_UNSURE,
        make_session=lambda: FakeSession({"*": "SECURE AREA"}),
    )
    pipeline.run(write_reqs(tmp_path))

    # both cases verified, THEN both reviewed - not interleaved
    assert log == ["verify", "verify", "review", "review"]


def test_each_stage_logs_before_it_starts(tmp_path, caplog):
    pipeline = Pipeline(
        make_ask("pass"),
        "https://site.test/login",
        reviewer=AutoReviewer(),
        make_session=lambda: FakeSession({"*": "SECURE AREA"}),
    )
    with caplog.at_level(logging.INFO, logger="claude_agents.acceptance"):
        pipeline.run(write_reqs(tmp_path))

    messages = [r.message for r in caplog.records]
    # one announce line per stage, in pipeline order
    assert any(m.startswith("fetch:") for m in messages)
    assert any(m.startswith("parse:") for m in messages)
    assert any(m.startswith("plan:") for m in messages)
    assert any(m.startswith("execute: running") for m in messages)
    assert any(m.startswith("execute: step 1/") for m in messages)  # per-step, before it runs
    assert any(m.startswith("verify:") for m in messages)
    assert any(m.startswith("review:") for m in messages)

    order = [m.split(":")[0] for m in messages if m.split(":")[0] in
             {"fetch", "parse", "plan", "execute", "verify", "review"}]
    assert order.index("fetch") < order.index("parse") < order.index("plan")
    assert order.index("plan") < order.index("execute") < order.index("verify")
    assert order.index("verify") < order.index("review")


def test_reports_render(tmp_path):
    pipeline = Pipeline(
        make_ask("pass"),
        "https://site.test/login",
        reviewer=AutoReviewer(),
        make_session=lambda: FakeSession({"*": "SECURE AREA"}),
    )
    report = pipeline.run(write_reqs(tmp_path))

    md = to_markdown(report)
    assert "# Acceptance run - reqs.md" in md
    assert "**PASS**" in md
    assert "ac-1 - One" in md

    lines: list[str] = []
    print_summary(report, out=lines.append)
    assert any("RESULT: PASS" in line for line in lines)
    assert any("ac-2" in line for line in lines)
