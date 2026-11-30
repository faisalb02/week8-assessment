import json
import re

from app.database import get_connection, get_current_timestamp


def mask_pii(text):
    """
    Mask email, phone number and card number in text.
    """

    if not isinstance(text, str):
        return text

    # Mask email address
    text = re.sub(
        r"\b([A-Za-z0-9])[A-Za-z0-9._%+-]*@([A-Za-z0-9.-]+\.[A-Za-z]{2,})\b",
        r"\1***@\2",
        text
    )

    # Mask credit/debit card number (13 to 19 digits)
    text = re.sub(
        r"\b(?:\d[ -]*?){13,19}\b",
        lambda match: "****" + re.sub(r"\D", "", match.group())[-4:],
        text
    )

    # Mask phone number (10 to 15 digits)
    text = re.sub(
        r"\b(?:\+?\d[\d -]{8,}\d)\b",
        lambda match: "****" + re.sub(r"\D", "", match.group())[-4:],
        text
    )

    return text


def mask_data(data):
    """
    Mask PII recursively inside strings, lists and dictionaries.
    """

    if isinstance(data, str):
        return mask_pii(data)

    if isinstance(data, dict):
        return {
            key: mask_data(value)
            for key, value in data.items()
        }

    if isinstance(data, list):
        return [
            mask_data(item)
            for item in data
        ]

    return data


def log_step(
    run_id,
    step,
    thought="",
    action="",
    action_input=None,
    observation="",
    tokens=0,
    status="running"
):
    """
    Save one agent step to the audit trail.
    PII is masked before saving.
    """

    safe_thought = mask_pii(thought)
    safe_action = mask_pii(action)
    safe_input = mask_data(action_input or {})
    safe_observation = mask_pii(observation)

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            """
            INSERT INTO agent_steps (
                run_id,
                timestamp,
                step,
                thought,
                action,
                action_input,
                observation,
                tokens,
                status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                run_id,
                get_current_timestamp(),
                step,
                safe_thought,
                safe_action,
                json.dumps(safe_input),
                safe_observation,
                tokens,
                status
            )
        )

        connection.commit()

        return cursor.lastrowid

    finally:
        connection.close()


def get_run_trail(run_id):
    """
    Return all audit steps for a run in step order.
    """

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT
                id,
                run_id,
                timestamp,
                step,
                thought,
                action,
                action_input,
                observation,
                tokens,
                status
            FROM agent_steps
            WHERE run_id = ?
            ORDER BY step, id
            """,
            (run_id,)
        )

        rows = cursor.fetchall()

        trail = []

        for row in rows:
            trail.append({
                "id": row["id"],
                "run_id": row["run_id"],
                "timestamp": row["timestamp"],
                "step": row["step"],
                "thought": row["thought"],
                "action": row["action"],
                "action_input": json.loads(
                    row["action_input"] or "{}"
                ),
                "observation": row["observation"],
                "tokens": row["tokens"],
                "status": row["status"]
            })

        return trail

    finally:
        connection.close()