import pytest

from app.database import initialize_database, get_connection
from app.approvals import (
    create_pending_action,
    approve_action,
    reject_action,
)
from app import approvals
from app.tools import execute_tool


@pytest.fixture(autouse=True)
def setup_database():
    """
    Prepare database before each test.
    Remove old pending actions.
    """

    initialize_database()

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            "DELETE FROM pending_actions"
        )

        connection.commit()

    finally:
        connection.close()


def test_approve_action_executes_tool(monkeypatch):
    """
    Approving a pending action should execute the tool.
    """

    executed_tools = []

    def fake_execute_tool(
        tool_name,
        action_input,
        approved=False
    ):
        executed_tools.append({
            "tool_name": tool_name,
            "action_input": action_input,
            "approved": approved,
        })

        return {
            "status": "executed",
            "observation": "Mock email sent successfully."
        }

    monkeypatch.setattr(
        approvals,
        "execute_tool",
        fake_execute_tool
    )

    pending = create_pending_action(
        run_id="run-approve-001",
        tool_name="draft_email",
        action_input={
            "to": "test@example.com",
            "subject": "Test",
            "body": "Hello"
        }
    )

    result = approve_action(pending["id"])

    assert result["status"] == "approved"

    assert len(executed_tools) == 1

    assert executed_tools[0]["tool_name"] == "draft_email"

    assert executed_tools[0]["approved"] is True


def test_reject_action_does_not_execute_tool(monkeypatch):
    """
    Rejecting a pending action must not execute the tool.
    """

    executed_tools = []

    def fake_execute_tool(
        tool_name,
        action_input,
        approved=False
    ):
        executed_tools.append(tool_name)

        return {
            "status": "executed"
        }

    monkeypatch.setattr(
        approvals,
        "execute_tool",
        fake_execute_tool
    )

    pending = create_pending_action(
        run_id="run-reject-001",
        tool_name="draft_email",
        action_input={
            "to": "test@example.com",
            "subject": "Test",
            "body": "Hello"
        }
    )

    result = reject_action(pending["id"])

    assert result["status"] == "rejected"

    assert len(executed_tools) == 0


def test_send_delete_cannot_execute_without_approval():
    """
    SEND_DELETE tool must require approval.
    """

    result = execute_tool(
        "draft_email",
        {
            "to": "test@example.com",
            "subject": "Test",
            "body": "Hello"
        },
        approved=False
    )

    assert result["status"] == "approval_required"

    assert result["risk_level"] == "SEND_DELETE"