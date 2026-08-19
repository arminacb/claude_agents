""" Basic arithmetic tool """
import ast
import operator
from typing import Any

from claude_agents.tools.base import Tool

_BIN_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
}
_UNARY_OPS = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}


def _safe_eval(node: ast.AST) -> float:
    """ Recursively evaluate an arithmetic AST node.

    Only numeric literals and +, -, *, / are allowed - no names, calls,
    attribute access, or exponentiation - so this can't be used to run
    arbitrary code or to trigger a big-int exponentiation DoS.
    """
    if isinstance(node, ast.Expression):
        return _safe_eval(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _BIN_OPS:
        return _BIN_OPS[type(node.op)](_safe_eval(node.left), _safe_eval(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPS:
        return _UNARY_OPS[type(node.op)](_safe_eval(node.operand))
    raise ValueError(f"Unsupported expression element: {ast.dump(node)}")


class CalculatorTool(Tool):
    name = "Calculator"
    description = "Evaluate a basic arithmetic expression, e.g. '12 * (3 - 4)'."
    input_schema = {
        "type": "object",
        "properties": {
            "expression": {
                "type": "string",
                "description": "The arithmetic expression to be evaluated."
            }
        },
        "required": ["expression"],
    }

    def run(self, **kwargs: Any) -> str:
        expression = kwargs.get("expression")
        if not isinstance(expression, str) or not expression.strip():
            return "Error: 'expression' must be a non-empty string."
        try:
            tree = ast.parse(expression, mode="eval")
            return str(_safe_eval(tree))
        except (SyntaxError, ValueError, ZeroDivisionError, TypeError):
            return "Error: Invalid expression."
