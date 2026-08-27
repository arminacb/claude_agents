""" Stage 4 tests. FakeSession replaces the network. """

from claude_agents.acceptance.executor import Executor
from claude_agents.acceptance.planner import Step, StepAction

from tests.claude_agents.test_acceptance.fakes import FakeSession

NAV = Step(StepAction.NAVIGATE, "https://site.test/login")
FILL_U = Step(StepAction.FILL, "Username", "tomsmith")
CLICK = Step(StepAction.CLICK, "Login")


def _login_success(session: FakeSession) -> None:
    session._url = "https://site.test/secure"


def test_happy_plan_all_steps_ok():
    session = FakeSession(
        {"https://site.test/secure": "You logged in. Logout"},
        on_click=_login_success,
    )
    steps = [NAV, FILL_U, CLICK, Step(StepAction.ASSERT_TEXT, "Logout")]

    trace = Executor(session).run(steps)

    assert [r.ok for r in trace.results] == [True, True, True, True]
    assert trace.assertions_passed is True
    assert trace.final_url == "https://site.test/secure"


def test_failed_assertion_is_recorded_and_the_run_continues():
    session = FakeSession({"*": "Nothing useful here"})
    steps = [
        NAV,
        Step(StepAction.ASSERT_TEXT, "Welcome"),   # fails
        Step(StepAction.ASSERT_TEXT, "Dashboard"),  # still runs
    ]

    trace = Executor(session).run(steps)

    assert [r.ok for r in trace.results] == [True, False, False]
    assert len(trace.results) == 3  # did not stop at the first failed assert
    assert trace.assertions_passed is False


def test_broken_interaction_step_stops_the_run():
    session = FakeSession({"*": "x"}, fail_on="fill")
    steps = [NAV, FILL_U, CLICK, Step(StepAction.ASSERT_TEXT, "never reached")]

    trace = Executor(session).run(steps)

    assert [r.step.action for r in trace.results] == [StepAction.NAVIGATE, StepAction.FILL]
    assert trace.results[-1].ok is False
    assert "injected failure" in trace.results[-1].detail


def test_trace_captures_the_final_page():
    session = FakeSession({"https://site.test/login": "Login page text"})
    trace = Executor(session).run([NAV, Step(StepAction.ASSERT_TEXT, "Login page")])

    assert trace.final_url == "https://site.test/login"
    assert "Login page text" in trace.final_text
