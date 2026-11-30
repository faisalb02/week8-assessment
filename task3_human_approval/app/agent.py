import uuid

from app.tools import TOOL_RISKS, execute_tool
from app.audit import log_step
from app.approvals import create_pending_action
from app.cost_control import (
    MAX_STEPS,
    start_run,
    record_tokens,
    finish_run,
)


def run_agent(
    user_id: str,
    goal: str,
    tool_name: str,
    action_input: dict,
    run_id: str = None,
):
    """
    Run one agent action with:
    - audit logging
    - human approval for risky actions
    - token budget
    - maximum step limit
    """

    if run_id is None:
        run_id = str(uuid.uuid4())

    # Check user hourly run limit
    start_run(user_id, run_id)

    risk_level = TOOL_RISKS.get(tool_name)

    if risk_level is None:
        finish_run(run_id, "failed")

        return {
            "status": "failed",
            "run_id": run_id,
            "message": "Unknown tool."
        }

    # Step 1: Log the agent's intention
    log_step(
        run_id=run_id,
        step=1,
        thought=goal,
        action=tool_name,
        action_input=action_input,
        observation="Checking tool risk level.",
        tokens=0,
        status="running"
    )

    # Stop if maximum steps reached
    if MAX_STEPS < 1:
        finish_run(run_id, "budget_exceeded")

        return {
            "status": "budget_exceeded",
            "run_id": run_id
        }

    # Risky action needs human approval
    if risk_level == "SEND_DELETE":
        pending = create_pending_action(
            run_id=run_id,
            tool_name=tool_name,
            action_input=action_input
        )

        log_step(
            run_id=run_id,
            step=2,
            thought="Waiting for human approval.",
            action="request_approval",
            action_input={
                "pending_action_id": pending["id"]
            },
            observation="Action is pending approval.",
            tokens=0,
            status="pending_approval"
        )

        finish_run(run_id, "pending_approval")

        return {
            "status": "pending_approval",
            "run_id": run_id,
            "pending_action": pending
        }

    # Execute READ / WRITE action
    result = execute_tool(
        tool_name,
        action_input,
        approved=False
    )

    # Record estimated tokens for this step
    token_result = record_tokens(
        run_id,
        100
    )

    if token_result["status"] == "budget_exceeded":
        finish_run(run_id, "budget_exceeded")

        return {
            "status": "budget_exceeded",
            "run_id": run_id,
            "result": result
        }

    log_step(
        run_id=run_id,
        step=2,
        thought="Tool execution completed.",
        action=tool_name,
        action_input=action_input,
        observation=str(result),
        tokens=100,
        status="completed"
    )

    finish_run(run_id, "completed")

    return {
        "status": "completed",
        "run_id": run_id,
        "result": result
    }