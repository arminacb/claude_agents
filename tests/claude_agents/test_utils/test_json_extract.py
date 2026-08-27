import pytest

from claude_agents.utils import extract_json


def test_plain_json_array():
    assert extract_json('[1, 2, 3]') == [1, 2, 3]


def test_plain_json_object():
    assert extract_json('{"a": 1}') == {"a": 1}


def test_strips_a_json_code_fence():
    reply = '```json\n[{"id": "x"}]\n```'
    assert extract_json(reply) == [{"id": "x"}]


def test_ignores_prose_around_the_json():
    reply = 'Sure! Here are the test cases:\n\n[{"id": "x"}]\n\nLet me know if you need changes.'
    assert extract_json(reply) == [{"id": "x"}]


def test_no_json_at_all_raises():
    with pytest.raises(ValueError):
        extract_json("I could not do that.")
