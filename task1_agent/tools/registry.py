from tools.sales_tool import query_sales
from tools.calculator_tool import calculate
from tools.kb_tool import search_kb
from tools.email_tool import draft_email


TOOL_FUNCTIONS = {
    "query_sales": query_sales,
    "calculate": calculate,
    "search_kb": search_kb,
    "draft_email": draft_email,
}


TOOL_SCHEMAS = {
    "query_sales": {
        "description": "Get monthly sales data",
        "parameters": {
            "month": "string"
        }
    },

    "calculate": {
        "description": "Calculate a mathematical expression",
        "parameters": {
            "expression": "string"
        }
    },

    "search_kb": {
        "description": "Search the company knowledge base",
        "parameters": {
            "query": "string"
        }
    },

    "draft_email": {
        "description": "Create a mock email",
        "parameters": {
            "to": "string",
            "subject": "string",
            "body": "string"
        }
    }
}