from fastapi.testclient import TestClient

from main import app


client = TestClient(app)


def test_seed_alert_is_unresolved_and_can_be_explained():
    alerts = client.get("/alerts/").json()
    assert len(alerts) == 10
    assert [alert["id"] for alert in alerts] == list(range(1, 11))
    assert alerts[0]["id"] == 1
    assert alerts[0]["resolved_by"] is None

    response = client.post("/alerts/1/explain")
    assert response.status_code == 200
    assert response.json()["severity"] == "critical"
    assert "96.5" in response.json()["explanation"]


def test_create_review_and_record_approval():
    response = client.post(
        "/reviews/",
        json={
            "alert_id": 1,
            "title": "High CPU utilization",
            "severity": "critical",
            "explanation": "CPU is above its threshold.",
            "needs_escalation": True,
        },
    )
    assert response.status_code == 201
    review_id = response.json()["id"]
    assert response.json()["decision"] is None

    decision = client.post(
        f"/reviews/{review_id}/decision",
        json={"decision": "approve"},
        follow_redirects=False,
    )
    assert decision.status_code == 303
    assert client.get(f"/reviews/{review_id}").json()["decision"] == "approve"
    assert client.get("/alerts/").json()[0]["review_status"] == "approve"


def test_review_is_not_created_for_unknown_alert():
    response = client.post(
        "/reviews/",
        json={
            "alert_id": 999,
            "title": "Missing alert",
            "severity": "high",
            "explanation": "No such alert.",
            "needs_escalation": True,
        },
    )
    assert response.status_code == 404