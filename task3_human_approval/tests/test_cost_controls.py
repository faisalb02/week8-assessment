import pytest
from fastapi import HTTPException

from app.database import initialize_database, get_connection
from app.cost_control import (
    start_run,
    record_tokens,
    finish_run,
    get_usage,
    simulate_runaway_loop,
    MAX_TOKENS_PER_RUN,
    MAX_RUNS_PER_HOUR,
    MAX_STEPS,
)


@pytest.fixture(autouse=True)
def setup_database():
    initialize_database()

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("DELETE FROM usage")
        cursor.execute("DELETE FROM agent_steps")

        connection.commit()

    finally:
        connection.close()


def test_user_maximum_five_runs_per_hour():
    user_id = "test-user"

    for number in range(1, MAX_RUNS_PER_HOUR + 1):
        result = start_run(
            user_id=user_id,
            run_id=f"run-{number}"
        )

        assert result["status"] == "started"

    # 6th run must return HTTP 429.
    with pytest.raises(HTTPException) as error:
        start_run(
            user_id=user_id,
            run_id="run-6"
        )

    assert error.value.status_code == 429


def test_token_budget_stops_run():
    start_run(
        user_id="token-user",
        run_id="token-run"
    )

    first_result = record_tokens(
        "token-run",
        MAX_TOKENS_PER_RUN - 100
    )

    assert first_result["status"] == "ok"

    second_result = record_tokens(
        "token-run",
        200
    )

    assert second_result["status"] == "budget_exceeded"

    finish_run(
        "token-run",
        "budget_exceeded"
    )

    usage = get_usage("token-user")

    assert usage["per_run"][0]["status"] == "budget_exceeded"


def test_usage_tracks_runs_and_tokens():
    start_run(
        user_id="usage-user",
        run_id="usage-run-1"
    )

    record_tokens(
        "usage-run-1",
        500
    )

    finish_run(
        "usage-run-1",
        "completed"
    )

    usage = get_usage("usage-user")

    assert usage["total_runs"] == 1
    assert usage["total_tokens"] == 500
    assert usage["per_user"]["usage-user"]["runs"] == 1
    assert usage["per_run"][0]["run_id"] == "usage-run-1"


def test_runaway_loop_stops_at_max_steps():
    result = simulate_runaway_loop(
        "runaway-test"
    )

    assert result["steps"] == MAX_STEPS
    assert result["status"] == "budget_exceeded"

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT COUNT(*)
            FROM agent_steps
            WHERE run_id = ?
            """,
            ("runaway-test",)
        )

        count = cursor.fetchone()[0]

        assert count == MAX_STEPS

    finally:
        connection.close()