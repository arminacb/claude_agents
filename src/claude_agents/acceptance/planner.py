""" Stage 3: turn one test case into an ordered list of concrete browser steps. """

from __future__ import annotations

import enum
import logging
from dataclasses import dataclass
from typing import Callable

from claude_agents.acceptance.parser import TestCase
from claude_agents.utils import extract_json

log = logging.getLogger(__name__)

Ask = Callable[[str], str]  # "prompt in, reply out" - real one at the entry point, canned in tests


class StepAction(str, enum.Enum):
    """ The complete set of actions the executor knows how to perform.

    Being an Enum means an action the model invents (``"scroll_to_footer"``) is rejected
    when we build the plan, not discovered halfway through a browser run.
    """

    NAVIGATE = "navigate"
    FILL = "fill"
    CLICK = "click"
    ASSERT_TEXT = "assert_text"


@dataclass
class Step:
    """ One line of a plan. ``value`` is only used by ``fill`` (the text to type). """

    action: StepAction
    target: str
    value: str | None = None


_ACTIONS = """\
navigate     target = a full URL to open
fill         target = a field (its label, placeholder, or css selector); value = text to type
click        target = a button or link (its visible text or a css selector)
assert_text  target = text that must be visible on the page after the preceding steps
"""

_PROMPT = """\
Turn the test case below into an ordered list of browser steps for an automated executor.

The application under test is at: {base_url}
The first step must be: navigate to exactly that URL. Do not invent any other URL.

Allowed actions (use these names exactly in "action"):
{actions}

Rules:
- Start with a "navigate" step to {base_url}.
- End with one or more "assert_text" steps that check the expected outcome.
- Return ONLY a JSON array of objects: {{"action": ..., "target": ..., "value": ... or null}}

--- TEST CASE ---
title:            {title}
requirement:      {requirement_text}
expected outcome: {expected_outcome}
--- END TEST CASE ---
"""


class ActionPlanner:
    def __init__(self, ask: Ask, base_url: str) -> None:
        self._ask = ask
        self._base_url = base_url

    def plan(self, case: TestCase) -> list[Step]:
        log.info("plan: %s - %s", case.id, case.title)
        reply = self._ask(
            _PROMPT.format(
                base_url=self._base_url,
                actions=_ACTIONS,
                title=case.title,
                requirement_text=case.requirement_text,
                expected_outcome=case.expected_outcome,
            )
        )

        raw_steps = extract_json(reply)
        if not isinstance(raw_steps, list) or not raw_steps:
            raise ValueError(f"expected a non-empty JSON array of steps, got {raw_steps!r}")

        steps: list[Step] = []
        for i, item in enumerate(raw_steps):
            try:
                action = StepAction(item["action"])
            except ValueError:
                allowed = ", ".join(a.value for a in StepAction)
                raise ValueError(
                    f"step {i}: unknown action {item.get('action')!r} (allowed: {allowed})"
                )

            target = str(item.get("target", "")).strip()
            if not target:
                raise ValueError(f"step {i}: '{action.value}' step has an empty target")

            steps.append(Step(action=action, target=target, value=item.get("value")))

        log.info("plan: %s - %d step(s)", case.id, len(steps))
        return steps
