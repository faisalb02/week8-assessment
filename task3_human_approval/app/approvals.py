import json
from datetime import datetime, timezone

from app.database import get_connection
from app.tools import execute_tool


def create_pending_action(
    run_id: str,
    tool_name: str,
    action_input: dict
):
    """
    Save a risky tool action as pending.
    Tool will NOT execute until approval.
    """

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            """
            INSERT INTO pending_actions (
                run_id,
                tool_name,
                action_input,
                status,
                created_at
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                run_id,
                tool_name,
                json.dumps(action_input),
                "pending",
                datetime.now(timezone.utc).isoformat()
            )
        )

        connection.commit()

        # Database automatically creates the integer ID.
        action_id = cursor.lastrowid

        return {
            "id": action_id,
            "run_id": run_id,
            "tool_name": tool_name,
            "action_input": action_input,
            "status": "pending"
        }

    finally:
        connection.close()


def get_pending_actions():
    """
    Return all actions waiting for human approval.
    """

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT
                id,
                run_id,
                tool_name,
                action_input,
                status
            FROM pending_actions
            WHERE status = 'pending'
            ORDER BY id
            """
        )

        rows = cursor.fetchall()

        actions = []

        for row in rows:
            actions.append({
                "id": row[0],
                "run_id": row[1],
                "tool_name": row[2],
                "action_input": json.loads(row[3]),
                "status": row[4]
            })

        return actions

    finally:
        connection.close()


def approve_action(action_id: int):
    """
    Approve a pending action and execute it.
    """

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT
                tool_name,
                action_input,
                status
            FROM pending_actions
            WHERE id = ?
            """,
            (action_id,)
        )

        row = cursor.fetchone()

        if row is None:
            return {
                "status": "error",
                "message": "Pending action not found."
            }

        tool_name, action_input_json, status = row

        if status != "pending":
            return {
                "status": "error",
                "message": "Action is not pending."
            }

        action_input = json.loads(action_input_json)

        # Update only if the action is still pending.
        cursor.execute(
            """
            UPDATE pending_actions
            SET status = 'approved'
            WHERE id = ?
            AND status = 'pending'
            """,
            (action_id,)
        )

        if cursor.rowcount != 1:
            connection.rollback()

            return {
                "status": "error",
                "message": "Action has already been processed."
            }

        connection.commit()

    finally:
        connection.close()

    # Execute the tool only after approval.
    result = execute_tool(
        tool_name,
        action_input,
        approved=True
    )

    # If execution failed, update the action status.
    if result.get("status") != "executed":
        connection = get_connection()

        try:
            cursor = connection.cursor()

            cursor.execute(
                """
                UPDATE pending_actions
                SET status = 'failed'
                WHERE id = ?
                """,
                (action_id,)
            )

            connection.commit()

        finally:
            connection.close()

        return {
            "status": "error",
            "action_id": action_id,
            "result": result
        }

    return {
        "status": "approved",
        "action_id": action_id,
        "result": result
    }


def reject_action(action_id: int):
    """
    Reject a pending action.
    Tool must NOT execute.
    """

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            """
            UPDATE pending_actions
            SET status = 'rejected'
            WHERE id = ?
            AND status = 'pending'
            """,
            (action_id,)
        )

        if cursor.rowcount != 1:
            connection.commit()

            return {
                "status": "error",
                "message": (
                    "Pending action not found "
                    "or already processed."
                )
            }

        connection.commit()

        return {
            "status": "rejected",
            "action_id": action_id,
            "message": "Action rejected. Tool was not executed."
        }

    finally:
        connection.close()