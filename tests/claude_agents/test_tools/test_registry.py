from typing import Any

import pytest

from claude_agents.exceptions import ToolExecutionError, ToolNotFoundError
from claude_agents.tools.base import Tool
from claude_agents.tools.calculator import CalculatorTool
from claude_agents.tools.registry import ToolRegistry


class _FailingTool(Tool):
    name = "Failing"
    description = "Always raises."
    input_schema = {"type": "object", "properties": {}}

    def run(self, **kwargs: Any) -> str:
        raise RuntimeError("boom")


def test_constructor_registers_initial_tools() -> None:
    registry = ToolRegistry([CalculatorTool()])

    assert registry.execute("Calculator", {"expression": "1 + 1"}) == "2"


def test_register_adds_a_tool() -> None:
    registry = ToolRegistry()
    registry.register(CalculatorTool())

    assert registry.execute("Calculator", {"expression": "3 * 3"}) == "9"


def test_to_api_schemas_aggregates_every_registered_tool() -> None:
    calculator = CalculatorTool()
    failing = _FailingTool()
    registry = ToolRegistry([calculator, failing])

    schemas = registry.to_api_schemas()

    assert schemas == [calculator.to_api_schema(), failing.to_api_schema()]


def test_execute_raises_tool_not_found_for_unknown_name() -> None:
    registry = ToolRegistry()

    with pytest.raises(ToolNotFoundError):
        registry.execute("Nonexistent", {})


def test_execute_wraps_tool_exception_as_tool_execution_error() -> None:
    registry = ToolRegistry([_FailingTool()])

    with pytest.raises(ToolExecutionError) as exc_info:
        registry.execute("Failing", {})

    assert exc_info.value.tool_name == "Failing"
    assert isinstance(exc_info.value.original_error, RuntimeError)
    assert str(exc_info.value.original_error) == "boom"
