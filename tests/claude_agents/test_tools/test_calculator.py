import pytest

from claude_agents.tools.calculator import CalculatorTool


@pytest.fixture
def calculator() -> CalculatorTool:
    return CalculatorTool()


@pytest.mark.parametrize(
    "expression, expected",
    [
        ("1 + 1", "2"),
        ("12 * (3 - 4) + 7 / 2", "-8.5"),
        ("-5 + 2", "-3"),
        ("+5", "5"),
        ("2 * 3 + 4 * 5", "26"),
        ("1 +   1  ", "2"),
    ],
)
def test_evaluates_normal_arithmetic(calculator: CalculatorTool, expression: str, expected: str) -> None:
    assert calculator.run(expression=expression) == expected


def test_division_by_zero_returns_error_message(calculator: CalculatorTool) -> None:
    assert calculator.run(expression="1 / 0") == "Error: Invalid expression."


@pytest.mark.parametrize(
    "expression",
    [
        "1 +",
        "1 + * 2",
        "(1 + 2",
        "  1 + 1",  # leading whitespace is an IndentationError, not tolerated
    ],
)
def test_malformed_syntax_returns_invalid_expression_error(calculator: CalculatorTool, expression: str) -> None:
    assert calculator.run(expression=expression) == "Error: Invalid expression."


@pytest.mark.parametrize("expression", ["", "   "])
def test_empty_expression_returns_non_empty_string_error(calculator: CalculatorTool, expression: str) -> None:
    assert calculator.run(expression=expression) == "Error: 'expression' must be a non-empty string."


@pytest.mark.parametrize("bad_input", [None, 42, ["1 + 1"], {}])
def test_non_string_expression_is_rejected_without_crashing(calculator: CalculatorTool, bad_input) -> None:
    assert calculator.run(expression=bad_input) == "Error: 'expression' must be a non-empty string."


def test_missing_expression_kwarg_is_rejected_without_crashing(calculator: CalculatorTool) -> None:
    assert calculator.run() == "Error: 'expression' must be a non-empty string."


@pytest.mark.parametrize(
    "expression",
    [
        "9**9**9**9",
        "2**64",
        "__import__('os')",
        "os.system('echo hi')",
        "open('x')",
        "[].__class__",
        "print(1)",
    ],
)
def test_unsafe_expressions_are_rejected_not_executed(calculator: CalculatorTool, expression: str) -> None:
    assert calculator.run(expression=expression) == "Error: Invalid expression."
