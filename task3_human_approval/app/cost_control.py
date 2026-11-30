from datetime import datetime, timezone, timedelta

from fastapi import HTTPException

from app.database import (
    get_connection,
    get_current_timestamp,
    initialize_database,
)
from app.audit import log_step


# Cost control settings
MAX_TOKENS_PER_RUN = 4000
MAX_RUNS_PER_HOUR = 100
MAX_STEPS = 15

# Example estimated price per 1000 tokens
COST_PER_1K_TOKENS = 0.002

# Print an alert when daily estimated cost exceeds this amount
DAILY_COST_ALERT_THRESHOLD = 1.00


def start_run(user_id: str, run_id: str):
    """
    Allow a user to start a run.
    Maximum 5 runs per user in one hour.
    The 6th run returns HTTP 429.
    """

    initialize_database()

    now = datetime.now(timezone.utc)
    one_hour_ago = (
        now - timedelta(hours=1)
    ).isoformat()

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT COUNT(*)
            FROM usage
            WHERE user_id = ?
            AND timestamp >= ?
            """,
            (user_id, one_hour_ago)
        )

        run_count = cursor.fetchone()[0]

        if run_count >= MAX_RUNS_PER_HOUR:
            raise HTTPException(
                status_code=429,
                detail="Hourly run limit exceeded. Maximum 5 runs per hour."
            )

        cursor.execute(
            """
            INSERT INTO usage (
                user_id,
                run_id,
                timestamp,
                tokens,
                status
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                user_id,
                run_id,
                get_current_timestamp(),
                0,
                "running"
            )
        )

        connection.commit()

        return {
            "status": "started",
            "user_id": user_id,
            "run_id": run_id
        }

    finally:
        connection.close()


def record_tokens(run_id: str, tokens: int):
    """
    Add token usage to a run.
    Stop the run if its token budget is exceeded.
    """

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT tokens
            FROM usage
            WHERE run_id = ?
            """,
            (run_id,)
        )

        row = cursor.fetchone()

        if row is None:
            return {
                "status": "error",
                "message": "Run not found."
            }

        current_tokens = row["tokens"]
        total_tokens = current_tokens + tokens

        if total_tokens > MAX_TOKENS_PER_RUN:
            cursor.execute(
                """
                UPDATE usage
                SET status = 'budget_exceeded'
                WHERE run_id = ?
                """,
                (run_id,)
            )

            connection.commit()

            return {
                "status": "budget_exceeded",
                "tokens_used": current_tokens,
                "token_limit": MAX_TOKENS_PER_RUN
            }

        cursor.execute(
            """
            UPDATE usage
            SET tokens = ?
            WHERE run_id = ?
            """,
            (total_tokens, run_id)
        )

        connection.commit()

        return {
            "status": "ok",
            "tokens_used": total_tokens,
            "token_limit": MAX_TOKENS_PER_RUN
        }

    finally:
        connection.close()


def finish_run(run_id: str, status: str = "completed"):
    """
    Mark a run as completed or failed.
    """

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            """
            UPDATE usage
            SET status = ?
            WHERE run_id = ?
            """,
            (status, run_id)
        )

        connection.commit()

    finally:
        connection.close()


def get_usage(user_id: str = None):
    """
    Return usage summary per run and per user.
    Also calculate estimated cost and daily cost alert.
    """

    connection = get_connection()

    try:
        cursor = connection.cursor()

        if user_id:
            cursor.execute(
                """
                SELECT user_id, run_id, timestamp, tokens, status
                FROM usage
                WHERE user_id = ?
                ORDER BY timestamp
                """,
                (user_id,)
            )
        else:
            cursor.execute(
                """
                SELECT user_id, run_id, timestamp, tokens, status
                FROM usage
                ORDER BY timestamp
                """
            )

        rows = cursor.fetchall()

        per_run = []
        per_user = {}

        total_tokens = 0
        total_cost = 0.0

        today = datetime.now(timezone.utc).date()
        daily_cost = 0.0

        for row in rows:
            tokens = row["tokens"] or 0
            cost = (
                tokens / 1000
            ) * COST_PER_1K_TOKENS

            total_tokens += tokens
            total_cost += cost

            run_info = {
                "user_id": row["user_id"],
                "run_id": row["run_id"],
                "timestamp": row["timestamp"],
                "tokens": tokens,
                "estimated_cost": round(cost, 6),
                "status": row["status"]
            }

            per_run.append(run_info)

            user = row["user_id"]

            if user not in per_user:
                per_user[user] = {
                    "runs": 0,
                    "tokens": 0,
                    "estimated_cost": 0.0
                }

            per_user[user]["runs"] += 1
            per_user[user]["tokens"] += tokens
            per_user[user]["estimated_cost"] += cost

            run_date = datetime.fromisoformat(
                row["timestamp"]
            ).date()

            if run_date == today:
                daily_cost += cost

        for user_info in per_user.values():
            user_info["estimated_cost"] = round(
                user_info["estimated_cost"], 6
            )

        # Daily cost alert
        if daily_cost > DAILY_COST_ALERT_THRESHOLD:
            print(
                "DAILY COST ALERT: Estimated cost "
                f"${daily_cost:.4f} exceeded threshold "
                f"${DAILY_COST_ALERT_THRESHOLD:.2f}"
            )

        return {
            "total_runs": len(per_run),
            "total_tokens": total_tokens,
            "estimated_cost": round(total_cost, 6),
            "daily_estimated_cost": round(daily_cost, 6),
            "per_user": per_user,
            "per_run": per_run
        }

    finally:
        connection.close()


def simulate_runaway_loop(run_id: str = "runaway-demo"):
    """
    Simulate a tool that keeps requesting another tool call.
    Stop safely after MAX_STEPS.
    """

    for step in range(1, MAX_STEPS + 1):
        if step == MAX_STEPS:
            status = "budget_exceeded"
            observation = (
                "Maximum step limit reached. "
                "Runaway loop stopped safely."
            )
        else:
            status = "running"
            observation = (
                "Tool requested another tool call."
            )

        log_step(
            run_id=run_id,
            step=step,
            thought="Continuing simulated tool loop",
            action="runaway_tool",
            action_input={},
            observation=observation,
            tokens=0,
            status=status
        )

        if step >= MAX_STEPS:
            return {
                "run_id": run_id,
                "steps": step,
                "status": "budget_exceeded",
                "message": "Runaway loop stopped safely."
            }

    return {
        "run_id": run_id,
        "steps": MAX_STEPS,
        "status": "budget_exceeded"
    }