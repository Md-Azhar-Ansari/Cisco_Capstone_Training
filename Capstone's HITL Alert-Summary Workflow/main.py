from __future__ import annotations

from datetime import datetime, timezone
from html import escape
import json
import os
from typing import Literal
from urllib.error import URLError
from urllib.parse import parse_qs, urlparse
from urllib.request import Request, urlopen
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request as FastAPIRequest
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import BaseModel, Field


Severity = Literal["critical", "high", "medium", "low"]
Decision = Literal["approve", "reject"]


class AlertCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    severity: Severity
    source: str = Field(min_length=1, max_length=100)
    metric_name: str = Field(min_length=1, max_length=100)
    metric_value: float
    threshold: float


class AlertResolution(BaseModel):
    resolved_by: str = Field(min_length=1, max_length=100)


class ReviewCreate(BaseModel):
    alert_id: int
    title: str
    severity: Severity
    explanation: str
    needs_escalation: bool
    resume_url: str | None = None


app = FastAPI(title="Capstone Alert Explainer", version="1.0.0")

_alerts: dict[int, dict] = {
    alert_id: {
        "id": alert_id,
        **alert,
        "resolved_by": None,
        "review_status": None,
    }
    for alert_id, alert in enumerate(
        [
            {
                "title": "High CPU utilization on api-gateway-prod-3",
                "severity": "critical",
                "source": "api-gateway",
                "metric_name": "cpu_utilization",
                "metric_value": 96.5,
                "threshold": 85.0,
            },
            {
                "title": "Memory pressure on checkout-worker-2",
                "severity": "high",
                "source": "checkout-worker",
                "metric_name": "memory_utilization",
                "metric_value": 91.2,
                "threshold": 80.0,
            },
            {
                "title": "Disk usage above target on reports-db-1",
                "severity": "medium",
                "source": "reports-db",
                "metric_name": "disk_utilization",
                "metric_value": 78.0,
                "threshold": 75.0,
            },
            {
                "title": "Elevated request latency on catalog-api",
                "severity": "high",
                "source": "catalog-api",
                "metric_name": "p95_latency_ms",
                "metric_value": 640.0,
                "threshold": 500.0,
            },
            {
                "title": "Packet loss detected on edge-router-4",
                "severity": "low",
                "source": "edge-router",
                "metric_name": "packet_loss_percent",
                "metric_value": 1.4,
                "threshold": 1.0,
            },
            {
                "title": "Repeated authentication failures on identity-api",
                "severity": "critical",
                "source": "identity-api",
                "metric_name": "failed_login_count",
                "metric_value": 147.0,
                "threshold": 50.0,
            },
            {
                "title": "Queue backlog on invoice-events",
                "severity": "medium",
                "source": "invoice-events",
                "metric_name": "queue_depth",
                "metric_value": 920.0,
                "threshold": 800.0,
            },
            {
                "title": "Database connection pool nearing capacity",
                "severity": "high",
                "source": "orders-db",
                "metric_name": "active_connections",
                "metric_value": 184.0,
                "threshold": 150.0,
            },
            {
                "title": "Worker restart count above baseline",
                "severity": "low",
                "source": "image-worker",
                "metric_name": "restart_count",
                "metric_value": 4.0,
                "threshold": 3.0,
            },
            {
                "title": "Increased server errors on checkout-api",
                "severity": "medium",
                "source": "checkout-api",
                "metric_name": "http_5xx_count",
                "metric_value": 37.0,
                "threshold": 20.0,
            },
        ],
        start=1,
    )
}
_reviews: dict[str, dict] = {}


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/alerts/")
def list_alerts() -> list[dict]:
    return list(_alerts.values())


@app.post("/alerts/", status_code=201)
def create_alert(alert: AlertCreate) -> dict:
    alert_id = max(_alerts, default=0) + 1
    record = {
        "id": alert_id,
        **alert.model_dump(),
        "resolved_by": None,
        "review_status": None,
    }
    _alerts[alert_id] = record
    return record


@app.post("/alerts/{alert_id}/explain")
def explain_alert(alert_id: int) -> dict:
    alert = _alerts.get(alert_id)
    if alert is None:
        raise HTTPException(status_code=404, detail="Alert not found")

    over_threshold = alert["metric_value"] - alert["threshold"]
    explanation = (
        f"This is a {alert['severity'].upper()} alert from {alert['source']}. "
        f"{alert['metric_name']} is {alert['metric_value']:.1f}, above the "
        f"threshold of {alert['threshold']:.1f} by {over_threshold:.1f}. "
        "Review the affected service and confirm whether the condition is ongoing."
    )
    return {
        "alert_id": alert["id"],
        "title": alert["title"],
        "severity": alert["severity"],
        "source": alert["source"],
        "metric_name": alert["metric_name"],
        "metric_value": alert["metric_value"],
        "threshold": alert["threshold"],
        "explanation": explanation,
        "generated_at": _utc_now(),
    }


@app.post("/alerts/{alert_id}/resolve")
def resolve_alert(alert_id: int, resolution: AlertResolution) -> dict:
    alert = _alerts.get(alert_id)
    if alert is None:
        raise HTTPException(status_code=404, detail="Alert not found")
    alert["resolved_by"] = resolution.resolved_by
    return alert


@app.post("/reviews/", status_code=201)
def create_review(review: ReviewCreate) -> dict:
    if review.alert_id not in _alerts:
        raise HTTPException(status_code=404, detail="Alert not found")

    review_id = uuid4().hex
    alert = _alerts[review.alert_id]
    if alert["review_status"]:
        existing = next(
            item for item in _reviews.values() if item["alert_id"] == review.alert_id
        )
        return {key: value for key, value in existing.items() if key != "resume_url"}

    record = {
        "id": review_id,
        **review.model_dump(exclude={"resume_url"}),
        "resume_url": review.resume_url,
        "decision": None,
        "created_at": _utc_now(),
    }
    _reviews[review_id] = record
    alert["review_status"] = "pending"
    return {key: value for key, value in record.items() if key != "resume_url"}


@app.get("/reviews/pending")
def pending_reviews() -> list[dict]:
    return [review for review in _reviews.values() if review["decision"] is None]


@app.get("/reviews", response_class=HTMLResponse)
def review_page() -> str:
    pending = pending_reviews()
    if not pending:
        return "<!doctype html><html><title>Alert reviews</title><body><h1>Alert reviews</h1><p>No alerts are waiting for review.</p></body></html>"

    cards = []
    for review in pending:
        cards.append(
            "<article>"
            f"<h2>{escape(review['title'])}</h2>"
            f"<p><strong>Severity:</strong> {escape(review['severity'])}</p>"
            f"<p>{escape(review['explanation'])}</p>"
            f"<form method=post action=/reviews/{escape(review['id'])}/decision>"
            "<button name=decision value=approve>Approve</button> "
            "<button name=decision value=reject>Reject</button></form></article>"
        )
    return (
        "<!doctype html><html><head><meta charset=utf-8><title>Alert reviews</title>"
        "<style>body{font:16px system-ui;max-width:760px;margin:40px auto;padding:0 20px;"
        "color:#20272b}article{border-top:1px solid #ccd3d5;padding:20px 0}"
        "button{padding:9px 16px;margin-right:8px;cursor:pointer}</style></head><body>"
        "<h1>Alert escalation review</h1>"
        + "".join(cards)
        + "</body></html>"
    )


@app.get("/reviews/{review_id}")
def get_review(review_id: str) -> dict:
    review = _reviews.get(review_id)
    if review is None:
        raise HTTPException(status_code=404, detail="Review not found")
    return {key: value for key, value in review.items() if key != "resume_url"}


@app.post("/reviews/{review_id}/decision")
async def submit_decision(review_id: str, request: FastAPIRequest) -> RedirectResponse:
    review = _reviews.get(review_id)
    if review is None:
        raise HTTPException(status_code=404, detail="Review not found")
    if review["decision"] is not None:
        raise HTTPException(status_code=409, detail="This review has already been decided")

    content_type = request.headers.get("content-type", "")
    if "application/json" in content_type:
        payload = await request.json()
        decision = payload.get("decision")
    else:
        form_data = await request.body()
        decision = parse_qs(form_data.decode()).get("decision", [None])[0]

    if decision not in ("approve", "reject"):
        raise HTTPException(status_code=422, detail="Decision must be approve or reject")

    resume_url = review["resume_url"]
    if resume_url:
        expected_origin = os.getenv("N8N_PUBLIC_BASE_URL", "http://localhost:5678").rstrip("/")
        if _origin(resume_url) != _origin(expected_origin):
            raise HTTPException(status_code=400, detail="The n8n resume URL does not match N8N_PUBLIC_BASE_URL")
        callback = Request(
            resume_url,
            data=json.dumps({"decision": decision, "review_id": review_id}).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urlopen(callback, timeout=10):
                pass
        except (URLError, TimeoutError) as error:
            raise HTTPException(status_code=502, detail="Could not resume the n8n execution") from error

    review["decision"] = decision
    review["decided_at"] = _utc_now()
    _alerts[review["alert_id"]]["review_status"] = decision
    return RedirectResponse("/reviews", status_code=303)


def _origin(url: str) -> str:
    parsed = urlparse(url)
    return f"{parsed.scheme}://{parsed.netloc}"