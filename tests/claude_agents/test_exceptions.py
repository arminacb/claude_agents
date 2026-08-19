from claude_agents.exceptions import ToolExecutionError


def test_tool_execution_error_preserves_tool_name_and_original_error() -> None:
    original = ValueError("bad input")

    error = ToolExecutionError("Calculator", original)

    assert error.tool_name == "Calculator"
    assert error.original_error is original
    assert str(error) == "Tool 'Calculator' failed: bad input"
