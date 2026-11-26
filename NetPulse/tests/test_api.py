import json
import io
import logging

import pytest
import structlog
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.database import Base, get_session
from app.db.dependencies import get_device_service
from app.main import app


@pytest.fixture
def log_output():
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    logger = logging.getLogger("netpulse")
    logger.addHandler(handler)
    try:
        yield stream
    finally:
        logger.removeHandler(handler)
        handler.close()


@pytest.fixture
def client(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'api.db'}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)

    def override_get_session():
        session = factory()
        try:
            yield session
            session.commit()
        except BaseException:
            session.rollback()
            raise
        finally:
            session.close()

    app.dependency_overrides[get_session] = override_get_session
    test_client = TestClient(app, raise_server_exceptions=False)
    try:
        yield test_client
    finally:
        test_client.close()
        app.dependency_overrides.clear()
        engine.dispose()


def events(stderr):
    return [json.loads(line) for line in stderr.splitlines() if line.startswith("{")]


def test_request_ids_and_domain_errors(client, log_output):
    generated = client.get("/health")
    assert generated.status_code == 200 and len(generated.headers["X-Request-ID"]) == 32
    supplied = client.get("/devices/missing", headers={"X-Request-ID": "lab-trace-301"})
    assert supplied.status_code == 404
    assert supplied.headers["X-Request-ID"] == "lab-trace-301"
    invalid = client.get("/health", headers={"X-Request-ID": "bad id"})
    assert invalid.headers["X-Request-ID"] != "bad id"
    captured = events(log_output.getvalue())
    trace = [event for event in captured if event.get("request_id") == "lab-trace-301"]
    assert len([event for event in trace if event["event"] == "domain_error" and event["level"] == "warning"]) == 1
    assert any(event["event"] == "request_completed" and event["status_code"] == 404 for event in trace)
    assert all("timestamp" in event for event in trace)


def test_workflow_and_correlated_logs(client, log_output):
    device = {"device_id": "RTR-401", "name": "Router", "device_type": "router",
              "ip_address": "192.168.10.41", "status": "online"}
    assert client.post("/devices", json=device).status_code == 201
    assert client.post("/devices", json=device).status_code == 409
    assert client.patch("/devices/RTR-401/status", json={"status": "invalid"}).status_code == 422
    response = client.patch("/devices/RTR-401/status", json={"status": "offline"},
                            headers={"X-Request-ID": "lab-trace-401"})
    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == "lab-trace-401"
    assert client.patch("/devices/RTR-401/status", json={"status": "offline"}).status_code == 200
    assert len(client.get("/alerts").json()) == 1
    assert client.get("/devices/summary").json() == {
        "total_devices": 1, "online_count": 0, "offline_count": 1, "device_types": ["router"]}
    assert client.get("/devices/RTR-401/probe").json() == {
        "device_id": "RTR-401", "reachable": True, "simulated": True}
    assert client.get("/devices/RTR-401").json()["status"] == "offline"
    assert len(client.get("/alerts").json()) == 1
    captured = events(log_output.getvalue())
    names = {event["event"] for event in captured if event.get("request_id") == "lab-trace-401"}
    assert {"device_status_changed", "offline_alert_created", "request_completed"} <= names


def test_rendered_logs_redact_sensitive_fields(log_output):
    structlog.get_logger("netpulse.test").info("redaction_test", token="DEMO-DO-NOT-USE", device_id="RTR-TEST")
    output = log_output.getvalue()
    assert "DEMO-DO-NOT-USE" not in output
    event = events(output)[-1]
    assert event["token"] == "***" and event["device_id"] == "RTR-TEST"


def test_unexpected_error_is_traced_without_exception_message(client, log_output):
    def failing_service():
        raise RuntimeError("DEMO-DO-NOT-USE")

    app.dependency_overrides[get_device_service] = failing_service
    response = client.get("/devices", headers={"X-Request-ID": "failure-test"})
    assert response.status_code == 500
    assert response.headers["X-Request-ID"] == "failure-test"
    output = log_output.getvalue()
    assert "DEMO-DO-NOT-USE" not in output
    trace = [event for event in events(output) if event.get("request_id") == "failure-test"]
    assert any(event["event"] == "request_failed" and event["stack_trace"] for event in trace)
    assert sum(event["event"] == "request_completed" and event["status_code"] == 500 for event in trace) == 1