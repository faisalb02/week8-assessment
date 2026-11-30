# Task 3 - Human Approval, Audit and Cost Controls

## Project Overview

This project demonstrates a safe AI agent with tool risk classification, human approval, audit logging, and cost controls.

## Features

- READ tools execute automatically.
- WRITE tools execute and send a notification.
- SEND_DELETE tools require human approval.
- Pending actions can be approved or rejected.
- Agent steps are stored in the database.
- Sensitive information is masked in audit logs.
- User run limits and token budgets are enforced.
- Runaway tool loops stop safely.

## Architecture

- `app/agent.py` - Agent execution and step tracking.
- `app/tools.py` - Tool functions and risk-level enforcement.
- `app/approvals.py` - Pending action, approval, and rejection logic.
- `app/audit.py` - Audit logging and PII masking.
- `app/cost_control.py` - Run limits, token budgets, and usage tracking.
- `app/database.py` - SQLite database connection and initialization.
- `app/main.py` - FastAPI application and API endpoints.
- `data/task3.db` - SQLite database.
- `tests/` - Automated tests.

## Setup

Create and activate a virtual environment:

```bash
python -m venv venv
```

Windows PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
pip install -r requirements.txt
```

## Run the Application

```bash
python -m uvicorn app.main:app --reload
```

Open the API documentation:

http://127.0.0.1:8000/docs

## Run Tests

```bash
pytest -v
```

## Human Approval Flow

1. The agent selects a SEND_DELETE tool.
2. A pending action is created.
3. The human reviews the action.
4. Approve executes the tool.
5. Reject prevents the tool from executing.

## Safety

Email and CRM operations are mock tools for demonstration. No real email or CRM system is connected.