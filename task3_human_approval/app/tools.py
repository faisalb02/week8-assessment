import ast
import operator



# 1. TOOL RISK LEVELS


TOOL_RISKS = {
    "query_sales": "READ",
    "search_kb": "READ",
    "calculate": "READ",

    "write_note": "WRITE",

    "draft_email": "SEND_DELETE",
    "update_crm": "SEND_DELETE",
}



# 2. TOOL FUNCTIONS


def query_sales(month: str):
    """Mock read-only sales lookup."""

    sales_data = {
        "January": 350000,
        "February": 410000,
        "March": 482000,
        "April": 520000,
        "May": 465000,
    }

    if month not in sales_data:
        raise ValueError("Sales data not found for this month")

    return sales_data[month]


def search_kb(query: str):
    """Mock knowledge-base search."""

    if "leave" in query.lower():
        return (
            "Leave Policy: Employees can apply for "
            "annual leave through the HR system."
        )

    return "No matching knowledge-base information found."


def calculate(expression: str):
    """Safely calculate math expressions without eval()."""

    if not isinstance(expression, str):
        raise ValueError("Expression must be a string")

    expression = expression.strip()

    if not expression:
        raise ValueError("Expression cannot be empty")

    if len(expression) > 200:
        raise ValueError("Expression is too long")

    allowed_operators = {
        ast.Add: operator.add,
        ast.Sub: operator.sub,
        ast.Mult: operator.mul,
        ast.Div: operator.truediv,
        ast.USub: operator.neg,
        ast.UAdd: operator.pos,
    }

    try:
        tree = ast.parse(expression, mode="eval")
    except SyntaxError:
        raise ValueError("Invalid mathematical expression")

    def evaluate(node):

        if isinstance(node, ast.Expression):
            return evaluate(node.body)

        if isinstance(node, ast.Constant):

            if isinstance(node.value, bool):
                raise ValueError("Boolean values are not allowed")

            if isinstance(node.value, (int, float)):
                return node.value

            raise ValueError("Only numbers are allowed")

        if isinstance(node, ast.BinOp):

            operation = type(node.op)

            if operation not in allowed_operators:
                raise ValueError("Operation is not allowed")

            left = evaluate(node.left)
            right = evaluate(node.right)

            return allowed_operators[operation](
                left,
                right
            )

        if isinstance(node, ast.UnaryOp):

            operation = type(node.op)

            if operation not in allowed_operators:
                raise ValueError("Operation is not allowed")

            return allowed_operators[operation](
                evaluate(node.operand)
            )

        raise ValueError("Unsupported expression")

    try:
        return evaluate(tree)

    except ZeroDivisionError:
        raise ValueError("Cannot divide by zero")


def write_note(note: str):
    """Mock WRITE operation."""

    if not isinstance(note, str) or not note.strip():
        raise ValueError("Note cannot be empty")

    return {
        "status": "written",
        "note": note,
        "message": "Mock note saved successfully.",
    }


def update_crm(customer_id: str, status: str):
    """Mock CRM update. Human approval is required."""

    return {
        "status": "updated",
        "customer_id": customer_id,
        "new_status": status,
        "message": "Mock CRM record updated.",
    }


def draft_email(to: str, subject: str, body: str):
    """Mock email send. Human approval is required."""

    return {
        "status": "sent",
        "to": to,
        "subject": subject,
        "message": "Mock email sent successfully.",
    }



# 3. TOOL REGISTRY


TOOL_FUNCTIONS = {
    "query_sales": query_sales,
    "search_kb": search_kb,
    "calculate": calculate,

    "write_note": write_note,

    "draft_email": draft_email,
    "update_crm": update_crm,
}


# Required arguments for each tool
TOOL_REQUIRED_ARGUMENTS = {
    "query_sales": ["month"],
    "search_kb": ["query"],
    "calculate": ["expression"],

    "write_note": ["note"],

    "draft_email": ["to", "subject", "body"],
    "update_crm": ["customer_id", "status"],
}



# 4. TOOL CONFIGURATION VALIDATION


VALID_RISK_LEVELS = {
    "READ",
    "WRITE",
    "SEND_DELETE",
}


def validate_tool_configuration():
    """Check that every registered tool has valid configuration."""

    for tool_name in TOOL_FUNCTIONS:

        if tool_name not in TOOL_RISKS:
            raise ValueError(
                f"Missing risk level for tool: {tool_name}"
            )

        if tool_name not in TOOL_REQUIRED_ARGUMENTS:
            raise ValueError(
                f"Missing required arguments for tool: {tool_name}"
            )

        if TOOL_RISKS[tool_name] not in VALID_RISK_LEVELS:
            raise ValueError(
                f"Invalid risk level for tool: {tool_name}"
            )

    for tool_name in TOOL_RISKS:

        if tool_name not in TOOL_FUNCTIONS:
            raise ValueError(
                f"Risk configured for unknown tool: {tool_name}"
            )


# Validate configuration when this module is loaded
validate_tool_configuration()



# 5. TOOL EXECUTION WITH RISK CHECK


def execute_tool(
    tool_name: str,
    args: dict,
    approved: bool = False
):
    """
    Execute a tool only after checking:
    1. Tool exists
    2. Arguments are valid
    3. Risk level is configured
    4. Human approval for SEND_DELETE
    """

    # Check whether tool exists
    if tool_name not in TOOL_FUNCTIONS:
        return {
            "status": "error",
            "observation": f"Unknown tool: {tool_name}",
        }

    # Check arguments are a dictionary
    if not isinstance(args, dict):
        return {
            "status": "error",
            "observation": "Tool arguments must be a JSON object.",
        }

    # Get and validate risk level
    risk_level = TOOL_RISKS.get(tool_name)

    if risk_level not in VALID_RISK_LEVELS:
        return {
            "status": "error",
            "tool_name": tool_name,
            "observation": "Tool risk level is missing or invalid.",
        }

    # Check required argument configuration
    required_args = TOOL_REQUIRED_ARGUMENTS.get(tool_name)

    if required_args is None:
        return {
            "status": "error",
            "risk_level": risk_level,
            "tool_name": tool_name,
            "observation": "Required argument configuration is missing.",
        }

    # Check required arguments are present
    for argument in required_args:

        if argument not in args:
            return {
                "status": "error",
                "risk_level": risk_level,
                "tool_name": tool_name,
                "observation": (
                    f"Missing required argument: {argument}"
                ),
            }

    # Check for unexpected arguments
    allowed_args = set(required_args)
    supplied_args = set(args)

    extra_args = supplied_args - allowed_args

    if extra_args:
        return {
            "status": "error",
            "risk_level": risk_level,
            "tool_name": tool_name,
            "observation": (
                f"Unexpected arguments: {sorted(extra_args)}"
            ),
        }

    
    # SEND_DELETE: Human approval required
    

    if risk_level == "SEND_DELETE" and approved is not True:
        return {
            "status": "approval_required",
            "risk_level": risk_level,
            "tool_name": tool_name,
            "action_input": args,
            "observation": (
                "Human approval is required before "
                "this tool can execute."
            ),
        }

    
    # Execute tool
    

    try:
        tool_function = TOOL_FUNCTIONS[tool_name]

        result = tool_function(**args)

        # WRITE tools execute and notify
        if risk_level == "WRITE":
            print(
                f"Notification: {tool_name} "
                "executed successfully."
            )

        return {
            "status": "executed",
            "risk_level": risk_level,
            "tool_name": tool_name,
            "observation": result,
        }

    except Exception as error:
        return {
            "status": "error",
            "risk_level": risk_level,
            "tool_name": tool_name,
            "observation": str(error),
        }