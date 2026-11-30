import pytest

from app.database import initialize_database, get_connection
from app.audit import log_step, get_run_trail


@pytest.fixture(autouse=True)
def setup_database():
    initialize_database()

    connection = get_connection()

    try:
        cursor = connection.cursor()
        cursor.execute("DELETE FROM agent_steps")
        connection.commit()

    finally:
        connection.close()


def test_log_step_saves_agent_step():
    log_step(
        run_id="audit-run-001",
        step=1,
        thought="Checking sales",
        action="query_sales",
        action_input={"month": "March"},
        observation="Sales are 482000",
        tokens=50,
        status="completed"
    )

    trail = get_run_trail("audit-run-001")

    assert len(trail) == 1
    assert trail[0]["step"] == 1
    assert trail[0]["action"] == "query_sales"
    assert trail[0]["tokens"] == 50
    assert trail[0]["status"] == "completed"


def test_log_step_masks_pii():
    log_step(
        run_id="audit-run-002",
        step=1,
        thought="Contact test@example.com",
        action="draft_email",
        action_input={
            "to": "test@example.com",
            "phone": "9876543210"
        },
        observation="Email prepared",
        tokens=10,
        status="completed"
    )

    trail = get_run_trail("audit-run-002")

    saved_thought = trail[0]["thought"]
    saved_input = trail[0]["action_input"]

    assert "test@example.com" not in saved_thought
    assert "test@example.com" not in str(saved_input)
    assert "9876543210" not in str(saved_input)


def test_run_trail_is_ordered():
    log_step(
        run_id="audit-run-003",
        step=2,
        action="calculate",
        observation="Second step",
        status="completed"
    )

    log_step(
        run_id="audit-run-003",
        step=1,
        action="query_sales",
        observation="First step",
        status="completed"
    )

    trail = get_run_trail("audit-run-003")

    assert len(trail) == 2
    assert trail[0]["step"] == 1
    assert trail[1]["step"] == 2