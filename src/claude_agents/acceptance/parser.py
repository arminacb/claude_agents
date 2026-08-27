""" Stage 2: parse the requirements document into individual test cases. """

from __future__ import annotations

import json
from dataclasses import dataclass

from anthropic import Anthropic

from claude_agents.acceptance.requirements_source import RequirementsDoc
from claude_agents.agents.base import Agent
from claude_agents.config import Config


@dataclass
class TestCase:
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


def _extract_json(text: str):
    """ Pull a JSON value out of a model reply, even if it's wrapped in prose or ``` fences. """
    text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # Slice from the first '[' or '{' to the last ']' or '}' and try that.
    start = min((i for i in (text.find("["), text.find("{")) if i != -1), default=-1)
    end = max(text.rfind("]"), text.rfind("}"))
    if start == -1 or end <= start:
        raise ValueError(f"no JSON found in model reply: {text[:120]!r}")
    return json.loads(text[start : end + 1])


class RequirementsParser:
    def __init__(self, client: Anthropic, config: Config) -> None:
        self._client = client
        self._config = config

    def parse(self, doc: RequirementsDoc) -> list[TestCase]:
        agent = Agent(self._client, self._config)  # fresh agent = no shared history
        reply = agent.think(_PROMPT.format(content=doc.content))

        raw_cases = _extract_json(reply)
        if not isinstance(raw_cases, list):
            raise ValueError(f"expected a JSON array of test cases, got {type(raw_cases).__name__}")

        return [
            TestCase(
                id=item["id"],
                title=item["title"],
                requirement_text=item["requirement_text"],
                expected_outcome=item["expected_outcome"],
            )
            for item in raw_cases
        ]
