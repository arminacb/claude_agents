""" Stage 2: parse the requirements document into individual test cases. """

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Callable

from claude_agents.acceptance.requirements_source import RequirementsDoc
from claude_agents.utils import extract_json

log = logging.getLogger(__name__)

# "Ask the model a question, get its reply." The entry point supplies the real thing
# (an Agent call); tests supply a canned string.
Ask = Callable[[str], str]


@dataclass
class TestCase:
    __test__ = False  # tell pytest this "Test*" class is not a test to collect

    id: str                 # short slug, e.g. "successful-login"
    title: str              # one human-readable line
    requirement_text: str   # the exact criterion being verified
    expected_outcome: str   # what you'd observe if the app is correct


_PROMPT = """\
Break the requirements document below into individual acceptance test cases.

Return a JSON array. Each element is an object with these keys:
  "id"               - a short slug, e.g. "successful-login"
  "title"            - one line, human readable
  "requirement_text" - the exact criterion this case verifies
  "expected_outcome" - what a tester should observe if the app is correct

Return ONLY the JSON array, nothing else.

--- REQUIREMENTS DOCUMENT ---
{content}
--- END DOCUMENT ---
"""


class RequirementsParser:
    def __init__(self, ask: Ask) -> None:
        self._ask = ask

    def parse(self, doc: RequirementsDoc) -> list[TestCase]:
        log.info("parse: asking the model to break %r into test cases", doc.source_id)
        reply = self._ask(_PROMPT.format(content=doc.content))

        raw_cases = extract_json(reply)
        if not isinstance(raw_cases, list):
            raise ValueError(f"expected a JSON array of test cases, got {type(raw_cases).__name__}")

        cases = [
            TestCase(
                id=item["id"],
                title=item["title"],
                requirement_text=item["requirement_text"],
                expected_outcome=item["expected_outcome"],
            )
            for item in raw_cases
        ]
        log.info("parse: got %d test case(s): %s", len(cases), ", ".join(c.id for c in cases))
        return cases
