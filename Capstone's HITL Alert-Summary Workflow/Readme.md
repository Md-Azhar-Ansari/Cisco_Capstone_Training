# Capstone's HITL Alert-Summary Workflow

A small alert API and an n8n workflow for reviewing real alert data before sending an escalation. The workflow checks for unreviewed alerts, gets an explanation from the API, and waits for a person to approve or reject the proposed action.

## Project layout

- `main.py` contains the alert API and the review page.
- `workflows/alert-summary-hitl.json` is the workflow export to import into n8n.
- `tests/` contains API and review-flow checks.
- `compose.yaml` starts the API and n8n locally.

The API starts with ten sample alerts across four severity levels, including critical alerts for testing the escalation path. Data is held in memory; restarting the API resets alerts and reviews.

## Run with Docker

From this folder, run:

```bash
docker compose up --build
```

Open the n8n editor at `http://localhost:5678`. The first run asks you to create an n8n owner account. The API is available at `http://localhost:8000`; its interactive endpoint page is at `http://localhost:8000/docs`.

Import `workflows/alert-summary-hitl.json` in n8n using **Import from File**. The workflow is disabled on import. In the **Post Approved Summary** node, replace the example webhook URL with a notification endpoint you control. Then save and activate the workflow.

The API review page is at `http://localhost:8000/reviews`. Keep it on a trusted local network for this lab; the sample review page does not include user authentication.

## Run the API without Docker

Python 3.10 or later is required.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn main:app --reload
```

To run n8n separately, change the API URLs in the imported workflow to an address that n8n can reach. `localhost` inside a container refers to that container, not your host machine.

## Try the API

List alerts:

```bash
curl http://127.0.0.1:8000/alerts/
```

Explain the seeded critical alert:

```bash
curl -X POST http://127.0.0.1:8000/alerts/1/explain
```

Add another alert:

```bash
curl -X POST http://127.0.0.1:8000/alerts/ \
	-H 'Content-Type: application/json' \
	-d '{"title":"High CPU utilization on api-gateway-prod-3","severity":"critical","source":"api-gateway","metric_name":"cpu_utilization","metric_value":96.5,"threshold":85.0}'
```

## Workflow behavior

Every five minutes, the workflow fetches alerts and keeps only unresolved alerts that have not already entered review. It calls `/alerts/{id}/explain`, scores critical alerts for escalation, and creates a pending review in the API. It then waits for a decision, checking once a minute.

Open the review page and choose **Approve** or **Reject**. Approval follows the notification branch; rejection is logged in the workflow and does not send a notification. An alert is marked as reviewed after a decision so the schedule does not send it again.

The PDF suggests placing an n8n Form node after the schedule. n8n's Form node is designed to follow a Form Trigger, so this project uses the API's review page as the human gate and n8n's Wait node to pause the run. The review decision still controls the downstream Switch branch.

## Validate

With the API running, check its health and run the test suite:

```bash
curl http://127.0.0.1:8000/health
pytest
```

In n8n, run the workflow manually once and confirm it reaches **Wait for Review Decision**. Submit a decision at `http://localhost:8000/reviews`, then inspect the execution: approval should reach **Post Approved Summary** and rejection should reach **Record Rejection**.