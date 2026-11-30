import json
import re
import math
import hashlib
import os
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

from tools.registry import TOOL_FUNCTIONS, TOOL_SCHEMAS


# =========================================================
# CONFIGURATION
# =========================================================

MAX_ITERATIONS = 15
TOKEN_BUDGET = 4000
MAX_RETRIES_PER_TOOL = 2
SHORT_TERM_MEMORY_SIZE = 6
MAX_LONG_TERM_MEMORIES = 100
MAX_RETRIEVED_MEMORIES = 3

FINAL_ANSWER_MARKER = "FINAL ANSWER:"

BASE_DIR = Path(__file__).resolve().parent
MEMORY_FILE = BASE_DIR / "memory" / "long_term.json"
ENV_FILE = BASE_DIR / ".env"

load_dotenv(ENV_FILE)


# =========================================================
# OPENROUTER CLIENT
# =========================================================

def create_llm_client():
    api_key = os.getenv("OPENROUTER_API_KEY")

    if not api_key:
        raise ValueError(
            "OPENROUTER_API_KEY missing. "
            "Task1 folder-la .env file check pannunga."
        )

    return OpenAI(
        api_key=api_key,
        base_url="https://openrouter.ai/api/v1"
    )


def get_llm_model():
    return os.getenv(
        "OPENROUTER_MODEL",
        "openrouter/free"
    )


# =========================================================
# STATE AND SHORT-TERM MEMORY
# =========================================================

def create_state(goal):
    return {
        "goal": goal,
        "messages": [
            {
                "role": "user",
                "content": goal
            }
        ],
        "steps": [],
        "tokens_used": 0,
        "status": "running"
    }


def add_short_term_message(state, role, content):
    state["messages"].append({
        "role": role,
        "content": str(content)
    })

    # Sliding window:
    # Keep only the latest 6 messages.
    state["messages"] = state["messages"][
        -SHORT_TERM_MEMORY_SIZE:
    ]


# =========================================================
# TOKEN ESTIMATION
# =========================================================

def estimate_tokens(text):
    """
    Approximate token estimate.
    Real LLM API usage is used when available.
    """

    if not text:
        return 0

    return max(1, len(str(text)) // 4)


def get_api_token_usage(response):
    """
    Get actual token usage from API response.
    Return None if provider does not supply usage.
    """

    usage = getattr(response, "usage", None)

    if usage is None:
        return None

    total_tokens = getattr(
        usage,
        "total_tokens",
        None
    )

    if total_tokens is not None:
        return int(total_tokens)

    prompt_tokens = getattr(
        usage,
        "prompt_tokens",
        0
    )

    completion_tokens = getattr(
        usage,
        "completion_tokens",
        0
    )

    return int(
        prompt_tokens + completion_tokens
    )


# =========================================================
# LOCAL VECTOR EMBEDDING
# =========================================================

def create_embedding(text):
    """
    Create a deterministic 64-dimensional
    hash-based vector for memory retrieval.

    This is a lightweight local vector representation.
    It does not require an external embedding API.
    """

    vector = [0.0] * 64

    words = re.findall(
        r"\w+",
        str(text).lower()
    )

    for word in words:
        hashed = int(
            hashlib.md5(
                word.encode("utf-8")
            ).hexdigest(),
            16
        )

        index = hashed % 64
        vector[index] += 1.0

    return vector


def cosine_similarity(vector1, vector2):
    if not vector1 or not vector2:
        return 0.0

    dot_product = sum(
        a * b
        for a, b in zip(vector1, vector2)
    )

    magnitude1 = math.sqrt(
        sum(a * a for a in vector1)
    )

    magnitude2 = math.sqrt(
        sum(b * b for b in vector2)
    )

    if magnitude1 == 0 or magnitude2 == 0:
        return 0.0

    return dot_product / (
        magnitude1 * magnitude2
    )


# =========================================================
# LONG-TERM MEMORY
# =========================================================

def load_memory():
    MEMORY_FILE.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    if not MEMORY_FILE.exists():
        return []

    try:
        with open(
            MEMORY_FILE,
            "r",
            encoding="utf-8"
        ) as file:
            memories = json.load(file)

        if not isinstance(memories, list):
            return []

        return memories

    except (
        json.JSONDecodeError,
        OSError
    ):
        return []


def save_memory(memories):
    MEMORY_FILE.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with open(
        MEMORY_FILE,
        "w",
        encoding="utf-8"
    ) as file:
        json.dump(
            memories,
            file,
            indent=4,
            ensure_ascii=False
        )


def retrieve_memory(goal):
    memories = load_memory()

    if not memories:
        return []

    goal_embedding = create_embedding(goal)

    scored_memories = []

    for memory in memories:
        if not isinstance(memory, dict):
            continue

        embedding = memory.get(
            "embedding",
            []
        )

        fact = memory.get(
            "fact",
            ""
        )

        if not embedding or not fact:
            continue

        score = cosine_similarity(
            goal_embedding,
            embedding
        )

        scored_memories.append({
            "score": score,
            "fact": fact
        })

    scored_memories.sort(
        key=lambda item: item["score"],
        reverse=True
    )

    relevant_memories = []

    for item in scored_memories[
        :MAX_RETRIEVED_MEMORIES
    ]:
        if item["score"] > 0:
            relevant_memories.append(
                item["fact"]
            )

    return relevant_memories


def store_memory(facts):
    memories = load_memory()

    for fact in facts:
        fact = str(fact).strip()

        if not fact:
            continue

        already_exists = any(
            memory.get("fact") == fact
            for memory in memories
            if isinstance(memory, dict)
        )

        if already_exists:
            continue

        memories.append({
            "fact": fact,
            "embedding": create_embedding(fact)
        })

    memories = memories[
        -MAX_LONG_TERM_MEMORIES:
    ]

    save_memory(memories)


# =========================================================
# GOAL HELPERS
# =========================================================

def extract_month(goal):
    months = [
        "January", "February", "March",
        "April", "May", "June",
        "July", "August", "September",
        "October", "November", "December"
    ]

    for month in months:
        if month.lower() in goal.lower():
            return month

    return "March"


def extract_percentage(goal):
    match = re.search(
        r"(\d+(?:\.\d+)?)\s*%",
        goal
    )

    if match:
        return float(match.group(1))

    return None


def extract_kb_query(goal):
    query = goal.lower()

    remove_words = [
        "search", "the", "knowledge",
        "base", "for", "in", "company",
        "please", "find", "look", "up"
    ]

    words = query.split()

    cleaned_words = [
        word
        for word in words
        if word not in remove_words
    ]

    return " ".join(cleaned_words).strip()


# =========================================================
# MOCK PLANNER
# =========================================================

def create_plan(goal):
    """
    Deterministic plan for mock mode.
    Does not call the LLM.
    """

    goal_lower = goal.lower()

    if "sales" in goal_lower:
        return [
            {
                "action": "query_sales",
                "action_input": {
                    "month": extract_month(goal)
                }
            }
        ]

    if "email" in goal_lower:
        return [
            {
                "action": "draft_email",
                "action_input": {
                    "to": "manager@example.com",
                    "subject": "Business Update",
                    "body": goal
                }
            }
        ]

    return [
        {
            "action": "search_kb",
            "action_input": {
                "query": extract_kb_query(goal)
            }
        }
    ]


# =========================================================
# TOOL ARGUMENT VALIDATION
# =========================================================

def validate_tool_arguments(tool_name, arguments):
    if tool_name not in TOOL_SCHEMAS:
        return "ERROR: Unknown tool"

    if not isinstance(arguments, dict):
        return (
            "ERROR: Arguments must be "
            "a JSON object"
        )

    schema = TOOL_SCHEMAS[tool_name]

    expected_parameters = schema.get(
        "parameters",
        {}
    )

    # Check required parameters.
    for parameter_name in expected_parameters:
        if parameter_name not in arguments:
            return (
                "ERROR: Missing required parameter: "
                + parameter_name
            )

    # Check unexpected parameters.
    for parameter_name in arguments:
        if parameter_name not in expected_parameters:
            return (
                "ERROR: Unexpected parameter: "
                + parameter_name
            )

    # Check parameter types when registry
    # provides simple type names.
    for parameter_name, expected_type in (
        expected_parameters.items()
    ):
        value = arguments[parameter_name]

        if expected_type == "string":
            if not isinstance(value, str):
                return (
                    "ERROR: Parameter "
                    + parameter_name
                    + " must be a string"
                )

        elif expected_type == "number":
            if (
                not isinstance(value, (int, float))
                or isinstance(value, bool)
            ):
                return (
                    "ERROR: Parameter "
                    + parameter_name
                    + " must be a number"
                )

        elif expected_type == "integer":
            if (
                not isinstance(value, int)
                or isinstance(value, bool)
            ):
                return (
                    "ERROR: Parameter "
                    + parameter_name
                    + " must be an integer"
                )

        elif expected_type == "boolean":
            if not isinstance(value, bool):
                return (
                    "ERROR: Parameter "
                    + parameter_name
                    + " must be a boolean"
                )

    return None


# =========================================================
# SAFE TOOL EXECUTION
# =========================================================

def execute_tool_safely(
    tool_name,
    arguments_json
):
    try:
        arguments = json.loads(
            arguments_json
        )

    except (
        json.JSONDecodeError,
        TypeError
    ):
        return "ERROR: Invalid JSON arguments"

    validation_error = validate_tool_arguments(
        tool_name,
        arguments
    )

    if validation_error:
        return validation_error

    if tool_name not in TOOL_FUNCTIONS:
        return (
            f"ERROR: Unknown tool: {tool_name}"
        )

    tool_function = TOOL_FUNCTIONS[
        tool_name
    ]

    try:
        result = tool_function(
            **arguments
        )

        if isinstance(result, (dict, list)):
            return json.dumps(
                result,
                ensure_ascii=False
            )

        return str(result)

    except Exception as error:
        return (
            "ERROR: "
            + str(error)
        )


# =========================================================
# TOOL DESCRIPTIONS FOR LLM
# =========================================================

def get_tools_description():
    descriptions = []

    for tool_name, schema in (
        TOOL_SCHEMAS.items()
    ):
        descriptions.append({
            "name": tool_name,
            "description": schema.get(
                "description",
                ""
            ),
            "parameters": schema.get(
                "parameters",
                {}
            )
        })

    return json.dumps(
        descriptions,
        indent=2,
        ensure_ascii=False
    )


# =========================================================
# LLM RESPONSE JSON PARSER
# =========================================================

def extract_json_from_response(
    response_text
):
    response_text = response_text.strip()

    response_text = re.sub(
        r"^```(?:json)?",
        "",
        response_text,
        flags=re.IGNORECASE
    )

    response_text = re.sub(
        r"```$",
        "",
        response_text
    ).strip()

    try:
        return json.loads(
            response_text
        )

    except json.JSONDecodeError:
        pass

    match = re.search(
        r"\{.*\}",
        response_text,
        flags=re.DOTALL
    )

    if match:
        return json.loads(
            match.group()
        )

    raise ValueError(
        "LLM response-la valid JSON kidaikkala: "
        + response_text
    )


# =========================================================
# OPENROUTER LLM ACTION
# =========================================================

def get_llm_action(state, memories):
    """
    LLM decides the next action.
    Returns:
        parsed response
        actual API token usage if available
    """

    client = create_llm_client()

    tools_description = get_tools_description()

    previous_steps = []

    for step in state["steps"]:
        previous_steps.append({
            "action": step["action"],
            "action_input": step["action_input"],
            "observation": step["observation"]
        })

    system_prompt = f"""
You are a business task agent.

Complete the user's goal by using the available tools.

Available tools:
{tools_description}

Rules:
1. Use only registered tools.
2. Use at least one tool before final answer.
3. Do not answer from memory alone.
4. Sales questions require query_sales.
5. Calculation questions require calculate.
6. Company information questions require search_kb.
7. Email drafting requires draft_email.
8. Tool arguments must be a JSON object.
9. Use observations to decide the next action.
10. Never claim a tool succeeded unless observation confirms it.
11. Do not reveal hidden chain-of-thought.
12. Give only a short action rationale.
13. Return ONLY valid JSON. No markdown.

For a tool action, return:
{{
  "thought": "Short action rationale",
  "action": "tool_name",
  "action_input": {{
    "parameter": "value"
  }}
}}

For a final answer, return:
{{
  "final_answer": "FINAL ANSWER: answer based on tool observations"
}}
"""

    user_prompt = {
        "goal": state["goal"],
        "relevant_memory": memories,
        "short_term_messages": state["messages"],
        "previous_steps": previous_steps,
        "tools_already_used": [
            step["action"]
            for step in state["steps"]
        ],
        "instruction": (
            "Choose the next tool action. "
            "Use tools before finalizing. "
            "If the goal is complete based on "
            "observations, return a final answer. "
            "Return JSON only."
        )
    }

    user_prompt_text = json.dumps(
        user_prompt,
        ensure_ascii=False
    )

    # ---------------------------------------------
    # CALL LLM - RETRY UP TO 3 TIMES
    # ---------------------------------------------

    response = None
    response_text = None

    for attempt in range(3):

        try:
            response = client.chat.completions.create(
                model=get_llm_model(),
                messages=[
                    {
                        "role": "system",
                        "content": system_prompt
                    },
                    {
                        "role": "user",
                        "content": user_prompt_text
                    }
                ],
                temperature=0.1,
                max_tokens=500
            )

        except Exception as error:
            print(
                f"LLM API error. Retry "
                f"{attempt + 1}/3: {error}"
            )
            continue

        if (
            response.choices
            and response.choices[0].message.content
        ):
            response_text = (
                response.choices[0].message.content
            )
            break

        print(
            f"Empty LLM response. Retry "
            f"{attempt + 1}/3"
        )

    # ---------------------------------------------
    # CHECK LLM RESPONSE
    # ---------------------------------------------

    if not response_text:
        raise ValueError(
            "LLM returned empty response "
            "after 3 attempts"
        )

    # ---------------------------------------------
    # PARSE JSON RESPONSE
    # ---------------------------------------------

    parsed_response = extract_json_from_response(
        response_text
    )

    if not isinstance(parsed_response, dict):
        raise ValueError(
            "LLM response must be a JSON object"
        )

    # ---------------------------------------------
    # GET TOKEN USAGE
    # ---------------------------------------------

    parsed_response["_llm_tokens"] = (
        get_api_token_usage(response)
    )

    if parsed_response["_llm_tokens"] is None:
        parsed_response["_llm_tokens"] = (
            estimate_tokens(
                system_prompt
                + user_prompt_text
                + response_text
            )
        )

    return parsed_response


# =========================================================
# MOCK FINAL ANSWER
# =========================================================

def build_final_answer(goal, steps):
    if not steps:
        return (
            "I could not complete the goal "
            "because no tool was executed."
        )

    if "sales" in goal.lower():
        sales_result = None
        calculation_result = None

        for step in steps:
            if step["action"] == "query_sales":
                sales_result = (
                    step["observation"]
                )

            elif step["action"] == "calculate":
                calculation_result = (
                    step["observation"]
                )

        if (
            sales_result is not None
            and calculation_result is not None
        ):
            return (
                f"Sales result: {sales_result}\n"
                f"Calculation result: "
                f"{calculation_result}"
            )

        if sales_result is not None:
            return (
                f"Sales result: {sales_result}"
            )

    return str(
        steps[-1]["observation"]
    )


# =========================================================
# AGENT MAIN LOOP
# =========================================================

def run_agent(
    goal,
    use_real_llm=False
):
    state = create_state(goal)

    print("\n" + "=" * 60)
    print("GOAL:", goal)
    print("=" * 60)

    # Retrieve long-term memories.
    memories = retrieve_memory(goal)

    if memories:
        print(
            "\nRelevant long-term memories:"
        )

        for memory in memories:
            print("-", memory)

    # Mock plan.
    plan = []

    if not use_real_llm:
        plan = create_plan(goal)

    # Retry count is tracked per tool.
    retry_counts = {}

    iteration = 0

    percentage = extract_percentage(
        goal
    )

    while iteration < MAX_ITERATIONS:

        # ---------------------------------------------
        # TOKEN BUDGET CHECK
        # ---------------------------------------------

        if state["tokens_used"] >= TOKEN_BUDGET:
            state["status"] = (
                "token_budget_exceeded"
            )

            print(
                "\nToken budget reached."
            )

            break

        # ---------------------------------------------
        # GET NEXT ACTION
        # ---------------------------------------------

        if use_real_llm:
            try:
                llm_response = (
                    get_llm_action(
                        state,
                        memories
                    )
                )

            except Exception as error:
                print(
                    "\nLLM ERROR:",
                    error
                )

                state["status"] = "error"
                break

            llm_tokens = llm_response.pop(
                "_llm_tokens",
                0
            )

            state["tokens_used"] += (
                llm_tokens or 0
            )

            if (
                state["tokens_used"]
                > TOKEN_BUDGET
            ):
                state["status"] = (
                    "token_budget_exceeded"
                )

                print(
                    "Token budget exceeded "
                    "after LLM response."
                )

                break

            # LLM final answer.
            if "final_answer" in llm_response:

                if not state["steps"]:
                    print(
                        "\nLLM tried to answer "
                        "without using a tool."
                    )

                    state["status"] = "error"
                    break

                final_answer = str(
                    llm_response[
                        "final_answer"
                    ]
                )

                if (
                    FINAL_ANSWER_MARKER
                    not in final_answer
                ):
                    final_answer = (
                        FINAL_ANSWER_MARKER
                        + " "
                        + final_answer
                    )

                state["final_answer"] = (
                    final_answer
                )

                add_short_term_message(
                    state,
                    "assistant",
                    final_answer
                )

                state["status"] = "completed"

                print(
                    "\n",
                    final_answer
                )

                break

            thought = str(
                llm_response.get(
                    "thought",
                    "I will use the selected tool."
                )
            )

            action = llm_response.get(
                "action"
            )

            action_input = (
                llm_response.get(
                    "action_input",
                    {}
                )
            )

            if not isinstance(
                action_input,
                dict
            ):
                print(
                    "Invalid action_input from LLM."
                )

                state["status"] = "error"
                break

            if action not in TOOL_FUNCTIONS:
                print(
                    "LLM selected unknown tool:",
                    action
                )

                state["status"] = "error"
                break

        else:
            # Mock mode.
            if iteration >= len(plan):
                break

            action_data = plan[
                iteration
            ]

            action = action_data[
                "action"
            ]

            action_input = action_data[
                "action_input"
            ]

            thought = (
                f"I need to use {action} "
                f"to make progress toward "
                f"the goal."
            )

        arguments_json = json.dumps(
            action_input,
            ensure_ascii=False
        )

        # ---------------------------------------------
        # PRINT THOUGHT / ACTION
        # ---------------------------------------------

        print(
            f"\n--- Iteration "
            f"{iteration + 1} ---"
        )

        print(
            "Thought:",
            thought
        )

        print(
            "Action:",
            action
        )

        print(
            "Action Input:",
            arguments_json
        )

        # ---------------------------------------------
        # TOKEN COUNT FOR STEP
        # ---------------------------------------------

        step_tokens = estimate_tokens(
            goal
            + thought
            + arguments_json
        )

        state["tokens_used"] += (
            step_tokens
        )

        if (
            state["tokens_used"]
            > TOKEN_BUDGET
        ):
            state["status"] = (
                "token_budget_exceeded"
            )

            print(
                "Token budget exceeded "
                "before tool execution."
            )

            break

        # ---------------------------------------------
        # EXECUTE TOOL WITH RETRIES
        # ---------------------------------------------

        observation = (
            execute_tool_safely(
                action,
                arguments_json
            )
        )

        retry_counts.setdefault(
            action,
            0
        )

        while (
            observation.startswith("ERROR:")
            and retry_counts[action]
            < MAX_RETRIES_PER_TOOL
        ):
            retry_counts[action] += 1

            print(
                f"Tool error. Retry "
                f"{retry_counts[action]}/"
                f"{MAX_RETRIES_PER_TOOL}"
            )

            observation = (
                execute_tool_safely(
                    action,
                    arguments_json
                )
            )

        # ---------------------------------------------
        # OBSERVATION
        # ---------------------------------------------

        print(
            "Observation:",
            observation
        )

        observation_tokens = (
            estimate_tokens(
                observation
            )
        )

        state["tokens_used"] += (
            observation_tokens
        )

        # ---------------------------------------------
        # SAVE STEP TO STATE
        # ---------------------------------------------

        step = {
            "thought": thought,
            "action": action,
            "action_input": action_input,
            "observation": observation
        }

        state["steps"].append(
            step
        )

        add_short_term_message(
            state,
            "assistant",
            thought
        )

        add_short_term_message(
            state,
            "tool",
            observation
        )

        # ---------------------------------------------
        # TOOL ERROR
        # ---------------------------------------------

        if observation.startswith(
            "ERROR:"
        ):
            state["status"] = "error"

            print(
                "\nTool failed after retries."
            )

            break

        # ---------------------------------------------
        # MOCK MODE: SALES PERCENTAGE
        # ---------------------------------------------

        if (
            not use_real_llm
            and action == "query_sales"
            and percentage is not None
        ):
            number_match = re.search(
                r"(\d+(?:\.\d+)?)",
                observation.replace(
                    ",",
                    ""
                )
            )

            if number_match:
                sales_number = float(
                    number_match.group(1)
                )

                expression = (
                    f"{sales_number} * "
                    f"{percentage} / 100"
                )

                plan.insert(
                    iteration + 1,
                    {
                        "action": "calculate",
                        "action_input": {
                            "expression": expression
                        }
                    }
                )

        iteration += 1

    # =====================================================
    # FINAL ANSWER IF NO LLM FINAL ANSWER
    # =====================================================

    if "final_answer" not in state:

        if (
            use_real_llm
            and state["steps"]
        ):
            final_answer = (
                "I completed the available "
                "tool steps. Here are the "
                "observations:\n"
            )

            for step in state["steps"]:
                final_answer += (
                    f"- {step['action']}: "
                    f"{step['observation']}\n"
                )

        else:
            final_answer = (
                build_final_answer(
                    goal,
                    state["steps"]
                )
            )

        if (
            FINAL_ANSWER_MARKER
            not in final_answer
        ):
            final_answer = (
                FINAL_ANSWER_MARKER
                + " "
                + final_answer
            )

        state["final_answer"] = (
            final_answer
        )

        add_short_term_message(
            state,
            "assistant",
            final_answer
        )

        print(
            "\n",
            final_answer
        )

    # =====================================================
    # FINAL STATUS
    # =====================================================

    if state["status"] == "running":

        if iteration >= MAX_ITERATIONS:
            state["status"] = (
                "max_iterations_reached"
            )

        elif "final_answer" in state:
            state["status"] = "completed"

        else:
            state["status"] = (
                "incomplete"
            )

    print(
        "\nStatus:",
        state["status"]
    )

    print(
        "Tokens used:",
        state["tokens_used"]
    )

    print(
        "Short-term memory messages:",
        len(state["messages"])
    )

    # =====================================================
    # SAVE LONG-TERM MEMORY
    # =====================================================

    facts = [
        f"User goal: {goal}",
        (
            "Agent result: "
            + state["final_answer"]
        )
    ]

    # 2 facts per run (within 1–3 requirement).
    store_memory(facts)

    return state