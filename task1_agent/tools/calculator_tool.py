import ast
import operator
import math


# Allowed mathematical operations
OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}


def calculate(expression: str) -> float:
    """
    Safely calculate mathematical expressions.
    eval() is not used.
    """

    if not isinstance(expression, str):
        raise ValueError("Expression must be a string")

    expression = expression.strip()

    if not expression:
        raise ValueError("Expression cannot be empty")

    if len(expression) > 200:
        raise ValueError("Expression is too long")

    try:
        tree = ast.parse(expression, mode="eval")

    except SyntaxError:
        raise ValueError("Invalid mathematical expression")

    def evaluate_node(node):

        # Expression
        if isinstance(node, ast.Expression):
            return evaluate_node(node.body)

        # Numbers
        if isinstance(node, ast.Constant):

            if (
                isinstance(node.value, bool)
                or not isinstance(node.value, (int, float))
            ):
                raise ValueError("Only numbers are allowed")

            return node.value

        # Binary operations: +, -, *, /, **
        if isinstance(node, ast.BinOp):

            operator_type = type(node.op)

            if operator_type not in OPERATORS:
                raise ValueError("Operation not allowed")

            left = evaluate_node(node.left)
            right = evaluate_node(node.right)

            # Prevent excessively large exponents
            if operator_type == ast.Pow:

                if abs(right) > 10:
                    raise ValueError("Exponent is too large")

                if abs(left) > 1e10:
                    raise ValueError("Base is too large")

            result = OPERATORS[operator_type](
                left,
                right
            )

            # Prevent infinity and NaN
            if not math.isfinite(result):
                raise ValueError("Invalid calculation result")

            # Prevent excessively large results
            if abs(result) > 1e100:
                raise ValueError("Result is too large")

            return result

        # Unary operations: -5, +5
        if isinstance(node, ast.UnaryOp):

            operator_type = type(node.op)

            if operator_type not in OPERATORS:
                raise ValueError("Operation not allowed")

            value = evaluate_node(node.operand)

            return OPERATORS[operator_type](value)

        # Reject function calls, variables and other syntax
        raise ValueError("Unsupported expression")

    try:

        result = evaluate_node(tree)

        if not math.isfinite(result):
            raise ValueError("Invalid calculation result")

        return result

    except ZeroDivisionError:
        raise ValueError("Cannot divide by zero")

    except OverflowError:
        raise ValueError("Calculation result is too large")