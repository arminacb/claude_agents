""" Stage 2 tests. The LLM is replaced by a canned ``ask`` - no API, no network. """

import json

import pytest

from claude_agents.acceptance.parser import RequirementsParser, TestCase
from claude_agents.acceptance.requirements_source import RequirementsDoc

_DOC = RequirementsDoc(source_id="reqs.md", content="AC-1: a user can log in.")

_GOOD_CASES = [
    {
        "id": "successful-login",
        "title": "Successful login",
        "requirement_text": "A user with valid credentials logs in.",
        "expected_outcome": "The user reaches a logged-in page.",
    }
]


def parser_that_replies(reply: str) -> RequirementsParser:
    return RequirementsParser(ask=lambda _prompt: reply)


def test_parses_clean_json_into_test_cases():
    cases = parser_that_replies(json.dumps(_GOOD_CASES)).parse(_DOC)

    assert cases == [
        TestCase(
            id="successful-login",
            title="Successful login",
            requirement_text="A user with valid credentials logs in.",
            expected_outcome="The user reaches a logged-in page.",
        )
    ]


def test_survives_a_fenced_reply():
    reply = "```json\n" + json.dumps(_GOOD_CASES) + "\n```"
    assert len(parser_that_replies(reply).parse(_DOC)) == 1


def test_rejects_a_non_list_payload():
    reply = json.dumps({"cases": _GOOD_CASES})  # object, not an array
    with pytest.raises(ValueError, match="array"):
        parser_that_replies(reply).parse(_DOC)


def test_the_ask_receives_the_document_content():
    seen = {}

    def ask(prompt: str) -> str:
        seen["prompt"] = prompt
        return json.dumps(_GOOD_CASES)

    RequirementsParser(ask).parse(_DOC)
    assert "AC-1: a user can log in." in seen["prompt"]
