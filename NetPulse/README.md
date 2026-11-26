# NetPulse

NetPulse is a beginner network-monitoring API. It simulates probes and does not contact real devices. It is a modular monolith: routes handle HTTP, the service owns business rules, repositories manage storage, and the event module records offline alerts.

## Run

From the `NetPulse` directory, using Python 3.11 or newer:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000/docs for interactive API documentation, or `/openapi.json` for the generated schema. FastAPI generates this schema from the route definitions and Pydantic models.

```bash
python -m pytest -q
python -m examples.async_probe_demo
python -m examples.sqlite_crud_demo
```

## API

- `GET /health`: health check.
- `POST /devices`: register a router, switch, or server; duplicates return 409.
- `GET /devices`, `GET /devices/{device_id}`: list or retrieve devices; missing IDs return 404.
- `PATCH /devices/{device_id}/status`: change status. Only an online-to-offline transition creates an alert.
- `GET /devices/summary`: counts by status and sorted unique device types.
- `GET /devices/{device_id}/probe`: simulated async reachability check; it changes no stored data.
- `GET /alerts`: list recorded alerts.

Invalid device types, statuses, and IPv4 addresses return 422. For example:

```bash
curl -X POST http://127.0.0.1:8000/devices -H 'Content-Type: application/json' -d '{"device_id":"RTR-401","name":"Branch Router","device_type":"router","ip_address":"192.168.10.41","status":"online"}'
curl -i -X PATCH http://127.0.0.1:8000/devices/RTR-401/status -H 'Content-Type: application/json' -H 'X-Request-ID: lab-trace-401' -d '{"status":"offline"}'
```

## Storage And Runtime

The API stores devices and alerts in `netpulse.db` in the current working directory. Start Uvicorn from `NetPulse` to use the intended file. Data survives restarts; the original in-memory repository remains available for isolated tests and loses its data on restart. The request-scoped session commits once on success and rolls back on failure, so an offline status and its alert are atomic. Tests and the CRUD demonstration use temporary databases, not the live file. The database and virtual environment are ignored by Git.

Uvicorn is an ASGI server and FastAPI is an ASGI application. ASGI supports asynchronous endpoints like the simulated probe, unlike the older synchronous WSGI interface. Database access uses synchronous SQLAlchemy: synchronous routes and the probe's synchronous lookup dependency run in a thread pool so the lookup does not block the event loop.

## Logging

Application events are JSON with `event`, `level`, `timestamp`, and `request_id`; device events also include `device_id`. A request ID connects events for one HTTP request, while a device ID identifies a stored device. Supply `X-Request-ID` with 1-64 letters, digits, underscores, or hyphens, or the API generates one and returns it in the response.

INFO records normal activity and request completion, WARNING records handled domain errors, and ERROR records unexpected failures with stack frame locations. Business events describe staged changes; the transaction can still fail before commit, so check the completion status. Uvicorn's own access and error logs are separate and may include request paths or exception details; configure them appropriately in sensitive environments.

Do not log credentials, request bodies, personal data, or connection strings. Redaction masks only top-level fields named `password`, `token`, `api_key`, `authorization`, or `secret`, case-insensitively. It is a last-resort safety net, not protection for nested structures, exception messages, or arbitrary text.