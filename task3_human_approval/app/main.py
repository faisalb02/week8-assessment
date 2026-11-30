from typing import Any
from fastapi.middleware.cors import CORSMiddleware

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from app.database import initialize_database
from app.agent import run_agent
from app.approvals import (
    get_pending_actions,
    approve_action,
    reject_action,
)
from app.audit import get_run_trail
from app.cost_control import get_usage


app = FastAPI(
    title="Task 3 - Human Approval and Agent Audit",
    description="Agent API with human approval, audit trail and cost controls",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5500",
        "http://localhost:5500"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def startup():
    """
    Initialize database tables when API starts.
    """
    initialize_database()


class RunRequest(BaseModel):
    user_id: str
    goal: str
    tool_name: str
    action_input: dict[str, Any] = Field(
        default_factory=dict
    )


@app.get("/")
def home():
    return {
        "message": "Task 3 Agent API is running."
    }


@app.post("/run")
def run(request: RunRequest):
    """
    Start an agent run.
    Risky actions will wait for human approval.
    """

    try:
        result = run_agent(
            user_id=request.user_id,
            goal=request.goal,
            tool_name=request.tool_name,
            action_input=request.action_input
        )

        return result

    except HTTPException:
        raise

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=str(error)
        )


@app.get("/pending-actions")
def pending_actions():
    """
    Get all actions waiting for approval.
    """
    return {
        "pending_actions": get_pending_actions()
    }


@app.post("/pending-actions/{action_id}/approve")
def approve_pending_action(action_id: int):
    """
    Approve a pending action and execute its tool.
    """

    result = approve_action(action_id)

    if result.get("status") == "error":
        raise HTTPException(
            status_code=404,
            detail=result.get("message", "Action could not be approved.")
        )

    return result


@app.post("/pending-actions/{action_id}/reject")
def reject_pending_action(action_id: int):
    """
    Reject a pending action.
    Rejected tool must not execute.
    """

    result = reject_action(action_id)

    if result.get("status") == "error":
        raise HTTPException(
            status_code=404,
            detail=result.get("message", "Action could not be rejected.")
        )

    return result


@app.get("/runs/{run_id}")
def run_history(run_id: str):
    """
    Get the audit trail for one run.
    """

    trail = get_run_trail(run_id)

    if not trail:
        raise HTTPException(
            status_code=404,
            detail="Run not found."
        )

    return {
        "run_id": run_id,
        "steps": trail
    }


@app.get("/usage")
def usage(user_id: str = None):
    """
    Get token and estimated cost usage.
    Optionally filter by user_id.
    """

    return get_usage(user_id)