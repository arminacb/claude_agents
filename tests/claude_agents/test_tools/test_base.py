from typing import Any

import pytest

from claude_agents.tools.base import Tool


class _EchoTool(Tool):
    name = "Echo"
    description = "Echoes its input back."
    input_schema = {
        "type": "object",
        "properties": {"text": {"type": "string"}},
        "required": ["text"],
    }

    def run(self, **kwargs: Any) -> str:
        return kwargs["text"]


def test_tool_cannot_be_instantiated_directly() -> None:
    with pytest.raises(TypeError):
        Tool()


def test_to_api_schema_returns_name_description_and_input_schema() -> None:
    tool = _EchoTool()

    assert tool.to_api_schema() == {
        "name": "Echo",
        "description": "Echoes its input back.",
        "input_schema": _EchoTool.input_schema,
    }


def test_concrete_tool_run_is_callable() -> None:
    tool = _EchoTool()

    assert tool.run(text="hi") == "hi"
